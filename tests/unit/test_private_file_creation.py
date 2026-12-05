from __future__ import annotations

import gzip
import io
import json
import os
import stat
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from app.core import conversation_archive, crypto
from app.modules.proxy._service import response_create
from app.modules.proxy._service.support import _WebSocketRequestState
from scripts.traffic_analysis import artifacts

pytestmark = [pytest.mark.unit, pytest.mark.skipif(os.name == "nt", reason="POSIX creation modes")]


@pytest.mark.parametrize("mask", [0, 0o022, 0o077])
def test_private_files_have_owner_only_access_at_creation(tmp_path, monkeypatch, mask):
    archive = tmp_path / "archive.gz"
    archive.write_bytes(gzip.compress(b"record\n") + b"incomplete")
    key = tmp_path / "master"
    seen = {}
    real_open, real_io_open = os.open, io.open

    def observe(path, fd):
        if not isinstance(path, int) and Path(path).parent == tmp_path:
            seen[Path(path).name] = stat.S_IMODE(os.fstat(fd).st_mode)

    def capture_open(path, flags, *args, **kwargs):
        fd = real_open(path, flags, *args, **kwargs)
        if flags & os.O_CREAT:
            observe(path, fd)
        return fd

    def capture_io_open(path, mode="r", *args, **kwargs):
        handle = real_io_open(path, mode, *args, **kwargs)
        if "w" in mode or "x" in mode:
            observe(path, handle.fileno())
        return handle

    monkeypatch.setattr(os, "open", capture_open)
    monkeypatch.setattr(io, "open", capture_io_open)
    monkeypatch.setattr(response_create, "_oversized_response_create_dump_dir", lambda: tmp_path)
    state = _WebSocketRequestState(
        request_id="sample",
        model=None,
        service_tier=None,
        reasoning_effort=None,
        api_key_reservation=None,
        started_at=0.0,
        request_text=json.dumps(
            {
                "max_output_tokens": 12,
                "headers": {"Authorization": "private", "X-Session-Token": "private", "Accept": "ok"},
            }
        ),
    )

    previous = os.umask(mask)
    try:
        assert crypto.get_or_create_key(key) == key.read_bytes()
        conversation_archive._recover_corrupt_gzip_archive(archive)
        artifacts.atomic_write_json(tmp_path / "headers.json", {"Accept": "ok"})
        assert response_create._write_response_create_dump(
            state, account_id_value=None, error_code="size", error_message=None, log_prefix="sample"
        )
    finally:
        os.umask(previous)

    assert any(name == key.name or name.startswith(".master.") for name in seen)
    assert any(name.startswith(".archive.gz.recovered-") for name in seen)
    assert any(name.startswith(".headers.json.") for name in seen)
    assert any(name.endswith(".response-create.json.gz") for name in seen)
    assert any(name.endswith(".meta.json") for name in seen)
    assert set(seen.values()) == {0o600}
    assert gzip.decompress(archive.read_bytes()) == b"record\n"
    dump = next(tmp_path.glob("*.response-create.json.gz"))
    saved = json.loads(gzip.decompress(dump.read_bytes()))
    assert saved["max_output_tokens"] == 12
    assert saved["headers"] == {
        "Authorization": "[redacted]",
        "X-Session-Token": "[redacted]",
        "Accept": "ok",
    }
    assert all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in (archive, key, dump, tmp_path / "headers.json"))


def test_concurrent_key_initializers_share_one_complete_key(tmp_path, monkeypatch):
    key = tmp_path / "master"
    barrier = Barrier(4, timeout=5)
    generate = crypto.Fernet.generate_key

    def simultaneous_key():
        barrier.wait()
        return generate()

    monkeypatch.setattr(crypto.Fernet, "generate_key", simultaneous_key)
    with ThreadPoolExecutor(max_workers=4) as pool:
        keys = list(pool.map(crypto.get_or_create_key, [key] * 4))
    assert keys == [key.read_bytes()] * 4
    assert list(tmp_path.iterdir()) == [key]
    crypto.Fernet(keys[0])
