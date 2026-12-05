from __future__ import annotations

import argparse
import glob
import logging
import os
import sqlite3
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Sequence

from app.core.config.settings import get_settings
from app.db.compact import sqlite_offline_maintenance
from app.db.sqlite_utils import IntegrityCheck, check_sqlite_integrity, sqlite_connection, sqlite_db_path_from_url

logger = logging.getLogger(__name__)

_SQLITE_SIDECAR_SUFFIXES = ("-wal", "-shm", "-journal")


@dataclass(slots=True)
class RecoveryOptions:
    source: Path
    output: Path
    replace: bool


@dataclass(slots=True)
class RecoveryOutcome:
    source: Path
    output: Path
    replaced: bool
    integrity: IntegrityCheck


def _timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def _default_output_path(source: Path) -> Path:
    suffix = source.suffix or ".db"
    return source.with_name(f"{source.stem}.recover-{_timestamp()}{suffix}")


def _sqlite_sidecar_paths(db_path: Path) -> tuple[Path, ...]:
    fixed = tuple(db_path.with_name(f"{db_path.name}{suffix}") for suffix in _SQLITE_SIDECAR_SUFFIXES)
    master = tuple(sorted(db_path.parent.glob(f"{glob.escape(db_path.name)}-mj*")))
    return (*fixed, *master)


def _is_sqlite_sidecar_path(database: Path, candidate: Path) -> bool:
    database_parent = os.path.normcase(str(database.parent))
    candidate_parent = os.path.normcase(str(candidate.parent))
    if database_parent != candidate_parent:
        return False

    database_name = os.path.normcase(database.name)
    candidate_name = os.path.normcase(candidate.name)
    fixed_names = {f"{database_name}{suffix}" for suffix in _SQLITE_SIDECAR_SUFFIXES}
    return candidate_name in fixed_names or candidate_name.startswith(f"{database_name}-mj")


def _validate_recovery_paths(source: Path, output: Path) -> None:
    # Check lexical names before resolving symlinks. A sidecar path can itself
    # be a symlink to a real database; resolving it first would hide the
    # source/output overlap and let cleanup unlink the caller's symlink.
    lexical_source = Path(os.path.abspath(source.expanduser()))
    lexical_output = Path(os.path.abspath(output.expanduser()))
    if _is_sqlite_sidecar_path(lexical_source, lexical_output):
        raise ValueError(f"output path overlaps a SQLite sidecar of source: {source} -> {output}")
    if _is_sqlite_sidecar_path(lexical_output, lexical_source):
        raise ValueError(f"source path overlaps a SQLite sidecar of output: {source} -> {output}")

    normalized_source = lexical_source.resolve(strict=False)
    normalized_output = lexical_output.resolve(strict=False)
    if normalized_source == normalized_output:
        raise ValueError(f"source and output paths must differ: {source}")
    if _is_sqlite_sidecar_path(normalized_source, normalized_output):
        raise ValueError(f"output path overlaps a SQLite sidecar of source: {source} -> {output}")
    if _is_sqlite_sidecar_path(normalized_output, normalized_source):
        raise ValueError(f"source path overlaps a SQLite sidecar of output: {source} -> {output}")


def _remove_sqlite_sidecars(db_path: Path) -> None:
    failures: list[tuple[Path, OSError]] = []
    for sidecar in _sqlite_sidecar_paths(db_path):
        try:
            sidecar.unlink(missing_ok=True)
        except OSError as exc:
            failures.append((sidecar, exc))
    if failures:
        details = "; ".join(f"{path}: {error}" for path, error in failures)
        raise RuntimeError(f"failed to remove SQLite sidecars: {details}")


@contextmanager
def _sqlite_recovery_lock(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Fence source export and output import with an exclusive SQLite lock.

    The lock blocks active writers while the source dump is generated and the
    recovered file is imported. The connection is closed when this context
    exits, before source sidecars are removed or any filesystem rename, because
    Windows rejects file mutations with an open handle. Sidecar cleanup and
    the renames therefore require the caller to keep external writers
    quiescent during the bounded post-probe window.
    """
    connection = sqlite3.connect(str(db_path), timeout=0, isolation_level=None)
    acquired = False
    try:
        try:
            connection.execute("BEGIN EXCLUSIVE")
            acquired = True
        except sqlite3.Error as exc:
            raise RuntimeError(f"could not acquire exclusive SQLite recovery lock for {db_path}: {exc}") from exc
        yield connection
    finally:
        try:
            if acquired:
                connection.rollback()
        finally:
            # Do not let a rollback failure strand the recovery handle. The
            # rollback exception is preserved while close remains guaranteed.
            connection.close()


def _backup_path(source: Path) -> Path:
    base = f"{source.name}.corrupt-{_timestamp()}"
    candidate = source.with_name(base)
    sequence = 0
    while any(os.path.lexists(path) for path in (candidate, *_sqlite_sidecar_paths(candidate))):
        sequence += 1
        candidate = source.with_name(f"{base}-{sequence}")
    return candidate


def _replace_recovered_database(source: Path, output: Path, backup: Path) -> None:
    # Keep the live name and its journals intact until the atomic install.
    # Links preserve the original bytes for rollback even if cleanup fails halfway.
    links: list[tuple[Path, Path]] = []
    installed = False
    try:
        for original in (source, *_sqlite_sidecar_paths(source)):
            saved = backup.with_name(backup.name + original.name[len(source.name) :])
            try:
                os.link(original, saved, follow_symlinks=False)
            except FileNotFoundError:
                if original == source:
                    raise
                continue
            links.append((original, saved))
        try:
            output.replace(source)
        finally:
            installed = not output.exists()
        _remove_sqlite_sidecars(source)
    except BaseException as exc:
        if installed:
            # Preserve the verified output and restore the backup without ever
            # opening the new database against the old journals.
            os.link(source, output)
            backup.replace(source)
            for original, saved in links[1:]:
                if not os.path.lexists(original):
                    os.link(saved, original, follow_symlinks=False)
        for _, saved in links:
            saved.unlink(missing_ok=True)
        if isinstance(exc, (OSError, RuntimeError)):
            raise RuntimeError(f"failed to install recovered SQLite database at {source}: {exc}") from exc
        raise


def _load_dump(connection: sqlite3.Connection) -> Iterator[str]:
    try:
        yield from connection.iterdump()
    except sqlite3.DatabaseError as exc:
        raise RuntimeError(f"failed to read sqlite dump: {exc}") from exc


def _write_dump(output: Path, dump: Iterator[str]) -> None:
    try:
        with sqlite_connection(output) as conn:
            conn.execute("PRAGMA foreign_keys=OFF")
            for statement in dump:
                conn.execute(statement)
    except sqlite3.DatabaseError as exc:
        raise RuntimeError(f"failed to write sqlite dump: {exc}") from exc


def recover_sqlite_db(options: RecoveryOptions) -> RecoveryOutcome:
    _validate_recovery_paths(options.source, options.output)
    if options.replace and options.source.is_symlink():
        raise ValueError("replacement requires a direct SQLite database path")
    if not options.source.exists():
        raise FileNotFoundError(f"sqlite database not found: {options.source}")
    if options.output.exists():
        raise FileExistsError(f"output database already exists: {options.output}")

    with sqlite_offline_maintenance(options.source) if options.replace else nullcontext():
        integrity = check_sqlite_integrity(options.source)
        if not integrity.ok:
            logger.warning("SQLite integrity check failed details=%s", integrity.details)
        else:
            logger.info("SQLite integrity check OK. Proceeding with export/import.")

        with _sqlite_recovery_lock(options.source) as source_connection:
            descriptor = os.open(options.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(descriptor)
            _remove_sqlite_sidecars(options.output)
            _write_dump(options.output, _load_dump(source_connection))

        _remove_sqlite_sidecars(options.output)

        if options.replace:
            if not options.source.exists():
                raise FileNotFoundError(f"sqlite database not found: {options.source}")
            recovered = check_sqlite_integrity(options.output, require_existing=True)
            if not recovered.ok:
                raise RuntimeError(f"recovered SQLite integrity check failed: {recovered.details}")
            backup = _backup_path(options.source)
            _replace_recovered_database(options.source, options.output, backup)
            return RecoveryOutcome(
                source=backup,
                output=options.source,
                replaced=True,
                integrity=integrity,
            )

        return RecoveryOutcome(
            source=options.source,
            output=options.output,
            replaced=False,
            integrity=integrity,
        )


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Recover a SQLite database from a streamed SQL dump.")
    parser.add_argument("--db", help="Path to sqlite database (defaults to settings.database_url)")
    parser.add_argument(
        "--output",
        help="Output sqlite database path (default: <db>.recover-<timestamp>.db)",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace the source database after recovery (source is renamed with .corrupt-<timestamp>)",
    )
    return parser.parse_args(args=argv)


def _resolve_source_path(db_path: str | None) -> Path:
    if db_path:
        return Path(db_path).expanduser()
    settings = get_settings()
    resolved = sqlite_db_path_from_url(settings.database_url)
    if resolved is None:
        raise RuntimeError("database_url is not a sqlite file path")
    return resolved


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    source = _resolve_source_path(args.db)
    output = Path(args.output).expanduser() if args.output else _default_output_path(source)
    outcome = recover_sqlite_db(RecoveryOptions(source=source, output=output, replace=bool(args.replace)))
    if outcome.replaced:
        logger.info("Recovered database written to %s (original saved at %s)", outcome.output, outcome.source)
    else:
        logger.info("Recovered database written to %s", outcome.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
