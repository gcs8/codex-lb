import errno
import os
import stat
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Event

import pytest
from cryptography.fernet import Fernet

from app.core.crypto import get_or_create_key

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("error", [errno.EPERM, errno.ENOTSUP])
def test_key_creation_without_hard_links(tmp_path, monkeypatch, error):
    path = tmp_path / "master"
    barrier = Barrier(4, timeout=5)

    def unsupported_link(*args):
        barrier.wait()
        raise OSError(error, "hard links unavailable")

    monkeypatch.setattr(os, "link", unsupported_link)
    with ThreadPoolExecutor(max_workers=4) as pool:
        keys = list(pool.map(get_or_create_key, [path] * 4))

    assert keys == [path.read_bytes()] * 4
    Fernet(keys[0])
    assert get_or_create_key(path) == keys[0]
    if os.name == "posix":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert list(tmp_path.iterdir()) == [path]


def test_reader_waits_for_exclusive_key_publication(tmp_path, monkeypatch):
    path = tmp_path / "master"
    reserved, reader_started = Event(), Event()
    replace, read_bytes = os.replace, Path.read_bytes

    def unsupported_link(*_args):
        raise OSError(errno.ENOTSUP, "hard links unavailable")

    def delayed_replace(source, destination):
        reserved.set()
        assert reader_started.wait(timeout=5)
        replace(source, destination)

    def observe_read(self):
        contents = read_bytes(self)
        if self == path and not contents:
            reader_started.set()
        return contents

    monkeypatch.setattr(os, "link", unsupported_link)
    monkeypatch.setattr(os, "replace", delayed_replace)
    monkeypatch.setattr(Path, "read_bytes", observe_read)
    with ThreadPoolExecutor(max_workers=2) as pool:
        creator = pool.submit(get_or_create_key, path)
        assert reserved.wait(timeout=5)
        reader = pool.submit(get_or_create_key, path)
        assert reader.result() == creator.result() == path.read_bytes()
    Fernet(path.read_bytes())
