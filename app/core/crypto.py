from __future__ import annotations

import errno
import os
import time
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

from cryptography.fernet import Fernet

from app.core.config.settings import get_settings


def _read_published_key(key_file: Path) -> bytes:
    key = key_file.read_bytes()
    if key:
        return key

    # A filesystem without hard links exposes the exclusive creation before
    # the initializer can publish the staged contents. Never use an empty key.
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline:
        time.sleep(0.01)
        key = key_file.read_bytes()
        if key:
            return key
    raise ValueError(f"Encryption key file is empty: {key_file}")


def _get_or_create_key(key_file: Path) -> bytes:
    key_file.parent.mkdir(parents=True, exist_ok=True)
    try:
        return _read_published_key(key_file)
    except FileNotFoundError:
        pass

    key = Fernet.generate_key()
    staging = key_file.with_name(f".{key_file.name}.{uuid4().hex}")
    fd = os.open(staging, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(key)
        # Linking the completed inode publishes once, including across processes.
        try:
            os.link(staging, key_file)
        except FileExistsError:
            return _read_published_key(key_file)
        except OSError as exc:
            if exc.errno not in (errno.EPERM, errno.ENOTSUP):
                raise
            try:
                reservation = os.open(key_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                return _read_published_key(key_file)
            os.close(reservation)
            try:
                os.replace(staging, key_file)
            except OSError:
                key_file.unlink()
                raise
        return key
    finally:
        staging.unlink(missing_ok=True)


class TokenEncryptor:
    def __init__(self, key: bytes | None = None, key_file: Path | None = None) -> None:
        if key:
            self._fernet = Fernet(key)
        else:
            self._fernet = get_token_encryptor(key_file)._fernet

    def encrypt(self, token: str) -> bytes:
        return self._fernet.encrypt(token.encode())

    def decrypt(self, encrypted: bytes) -> str:
        return self._fernet.decrypt(encrypted).decode()


@lru_cache(maxsize=8)
def _file_encryptor(path: Path, mtime_ns: int, size: int, inode: int, ctime_ns: int) -> TokenEncryptor:
    key = path.read_bytes()
    if not key:
        raise ValueError("Encryption key file is empty")
    return TokenEncryptor(key=key)


def get_token_encryptor(key_file: Path | None = None) -> TokenEncryptor:
    path = key_file or get_settings().encryption_key_file
    try:
        stat = path.stat()
    except FileNotFoundError:
        _get_or_create_key(path)
        stat = path.stat()
    return _file_encryptor(path, stat.st_mtime_ns, stat.st_size, stat.st_ino, stat.st_ctime_ns)


def get_or_create_key(key_file: Path | None = None) -> bytes:
    settings = get_settings()
    resolved_file = key_file or settings.encryption_key_file
    return _get_or_create_key(resolved_file)
