from __future__ import annotations

import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from app.db.sqlite_utils import sqlite_connection


def _snapshots(source: Path) -> list[tuple[str, int, Path]]:
    pattern = re.compile(
        rf"{re.escape(source.stem)}\.pre-migrate-(\d{{8}}T\d{{6}}Z)(?:-(\d+))?{re.escape(source.suffix)}"
    )
    snapshots = []
    for path in source.parent.iterdir():
        match = pattern.fullmatch(path.name)
        if match and path.is_file():
            snapshots.append((match[1], int(match[2] or 0), path))
    return sorted(snapshots)


def list_sqlite_pre_migration_backups(source: Path) -> list[Path]:
    return [path for _, _, path in _snapshots(source)]


def _sqlite_backup(source: Path, backup_path: Path) -> None:
    with sqlite_connection(source) as source_conn, sqlite_connection(backup_path) as backup_conn:
        source_conn.backup(backup_conn)
        backup_conn.execute("PRAGMA journal_mode=DELETE")


def create_sqlite_pre_migration_backup(
    source: Path,
    *,
    max_files: int,
    now: datetime | None = None,
) -> Path:
    if max_files < 1:
        raise ValueError("max_files must be >= 1")
    if not source.exists():
        raise FileNotFoundError(f"sqlite database not found: {source}")

    timestamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    snapshots = _snapshots(source)
    sequence = 1 + max((seq for stamp, seq, _ in snapshots if stamp == timestamp), default=-1)
    suffix = f"-{sequence}" if sequence else ""
    backup = source.with_name(f"{source.stem}.pre-migrate-{timestamp}{suffix}{source.suffix}")

    descriptor, name = tempfile.mkstemp(dir=source.parent, prefix=".pre-migrate-", suffix=".tmp")
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "rb") as handle:
            _sqlite_backup(source, temporary)
            os.fsync(handle.fileno())
        os.replace(temporary, backup)
    finally:
        temporary.unlink(missing_ok=True)

    for _, _, old in snapshots[: max(0, len(snapshots) + 1 - max_files)]:
        old.unlink()
    return backup
