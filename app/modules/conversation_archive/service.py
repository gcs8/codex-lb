from __future__ import annotations

import gzip
import json
import zlib
from collections import OrderedDict
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from stat import S_ISREG
from threading import Lock
from typing import Any

from app.core.config.settings import get_settings

_JSONL_SUFFIX = ".jsonl"
_GZIP_JSONL_SUFFIX = ".jsonl.gz"


# A fixed-size membership filter for each recently read file. Collisions
# only cause extra reads. Incomplete scans never publish a filter.
_ARCHIVE_MASK_BYTES = 8192
_file_masks: OrderedDict[tuple[Path, int, int, int, int], bytes] = OrderedDict()
_file_masks_lock = Lock()


def _records_for_request(path: Path, request_id: str | None) -> Iterator[dict[str, Any]]:
    if not request_id:
        yield from _iter_records(path)
        return
    try:
        stat = path.stat()
    except FileNotFoundError:
        return
    if not S_ISREG(stat.st_mode):
        return
    signature = (path, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
    with _file_masks_lock:
        known = _file_masks.get(signature)
        if known is not None:
            _file_masks.move_to_end(signature)
    if known is not None:
        slot = hash(request_id) % (_ARCHIVE_MASK_BYTES * 8)
        if known[slot // 8] & (1 << (slot % 8)):
            yield from _iter_records(path)
        return
    mask = bytearray(_ARCHIVE_MASK_BYTES)
    for record in _iter_records(path):
        slot = hash(str(record.get("request_id") or "")) % (_ARCHIVE_MASK_BYTES * 8)
        mask[slot // 8] |= 1 << (slot % 8)
        yield record
    # Do not associate a concurrent rotation/append with the old signature.
    try:
        after = path.stat()
    except FileNotFoundError:
        return
    if signature[1:] == (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        with _file_masks_lock:
            _file_masks[signature] = bytes(mask)
            if len(_file_masks) > 512:
                _file_masks.popitem(last=False)


@dataclass(frozen=True)
class ConversationArchivePage:
    records: list[dict[str, Any]]
    total: int
    has_more: bool


class ConversationArchiveNotFoundError(ValueError):
    pass


class ConversationArchiveInvalidFileError(ValueError):
    pass


def read_archive_records(
    *,
    filename: str | None,
    limit: int,
    offset: int,
    direction: str | None = None,
    kind: str | None = None,
    transport: str | None = None,
    request_id: str | None = None,
    requested_at: datetime | None = None,
) -> ConversationArchivePage:
    paths = _archive_paths_for_lookup(filename=filename, requested_at=requested_at, request_id=request_id)
    records: list[dict[str, Any]] = []
    total = 0
    end = offset + limit

    for path in sorted(paths, key=lambda item: item.name):
        for record in _records_for_request(path, request_id):
            if not _record_matches(
                record,
                direction=direction,
                kind=kind,
                transport=transport,
                request_id=request_id,
            ):
                continue
            if offset <= total < end:
                records.append({**record, "_archive_file": path.name})
            total += 1

    return ConversationArchivePage(
        records=records,
        total=total,
        has_more=end < total,
    )


def _archive_paths_for_lookup(
    *,
    filename: str | None,
    requested_at: datetime | None,
    request_id: str | None,
) -> list[Path]:
    if filename:
        return [_resolve_archive_file(filename)]
    directory = _archive_dir()
    # A request may span arbitrarily many files. Filter by file membership
    # when a request ID is provided and use the time hint for time-only reads.
    if requested_at is None or request_id is not None:
        return list(_iter_archive_paths(directory))

    requested_at_utc = requested_at.astimezone(UTC)
    hourly_stems = [(requested_at_utc + timedelta(hours=delta)).strftime("%Y-%m-%dT%H") for delta in (-1, 0, 1)]
    daily_stems = {
        requested_at_utc.strftime("%Y-%m-%d"),
        (requested_at_utc.date() - timedelta(days=1)).strftime("%Y-%m-%d"),
        (requested_at_utc.date() + timedelta(days=1)).strftime("%Y-%m-%d"),
    }
    candidates: list[Path] = []
    for stem in hourly_stems:
        candidates.extend(
            (
                directory / f"{stem}{_GZIP_JSONL_SUFFIX}",
                directory / f"{stem}{_JSONL_SUFFIX}",
            )
        )
    for stem in daily_stems:
        candidates.extend(
            (
                directory / f"{stem}{_GZIP_JSONL_SUFFIX}",
                directory / f"{stem}{_JSONL_SUFFIX}",
            )
        )
    return [path for path in candidates if path.exists() and path.is_file()]


def _archive_dir() -> Path:
    return Path(getattr(get_settings(), "conversation_archive_dir")).expanduser()


def _iter_archive_paths(directory: Path) -> Iterator[Path]:
    yield from directory.glob(f"*{_JSONL_SUFFIX}")
    yield from directory.glob(f"*{_GZIP_JSONL_SUFFIX}")


def _resolve_archive_file(filename: str) -> Path:
    if Path(filename).name != filename or not (
        filename.endswith(_JSONL_SUFFIX) or filename.endswith(_GZIP_JSONL_SUFFIX)
    ):
        raise ConversationArchiveInvalidFileError("Invalid conversation archive file name")

    path = _archive_dir() / filename
    if not path.exists() or not path.is_file():
        raise ConversationArchiveNotFoundError("Conversation archive file not found")
    return path


def _iter_records(path: Path) -> Iterator[dict[str, Any]]:
    opener = gzip.open if path.name.endswith(_GZIP_JSONL_SUFFIX) else Path.open
    try:
        with opener(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    parsed = json.loads(stripped)
                except json.JSONDecodeError:
                    continue
                if isinstance(parsed, dict):
                    yield parsed
    except (EOFError, gzip.BadGzipFile, zlib.error):
        return


def _record_matches(
    record: dict[str, Any],
    *,
    direction: str | None,
    kind: str | None,
    transport: str | None,
    request_id: str | None,
) -> bool:
    if direction and record.get("direction") != direction:
        return False
    if kind and record.get("kind") != kind:
        return False
    if transport and record.get("transport") != transport:
        return False
    if request_id and str(record.get("request_id") or "") != request_id:
        return False
    return True
