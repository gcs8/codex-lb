from __future__ import annotations

import os

import pytest
from cryptography.fernet import Fernet, InvalidToken

from app.core.crypto import TokenEncryptor, get_token_encryptor

pytestmark = pytest.mark.unit


def test_file_encryptor_reloads_replacement_with_same_size_and_mtime(tmp_path):
    path = tmp_path / "key"
    first = get_token_encryptor(path)
    token = first.encrypt("sample")
    assert get_token_encryptor(path) is first
    assert TokenEncryptor(key_file=path).decrypt(token) == "sample"

    stat = path.stat()
    replacement = tmp_path / "replacement"
    replacement.write_bytes(Fernet.generate_key())
    os.utime(replacement, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    replacement.replace(path)
    with pytest.raises(InvalidToken):
        get_token_encryptor(path).decrypt(token)
