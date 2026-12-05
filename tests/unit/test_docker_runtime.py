from __future__ import annotations

import os
import runpy
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

pytestmark = pytest.mark.unit
_ROOT = Path(__file__).resolve().parents[2]
_SWITCH = "CODEX_LB_DATABASE_MIGRATE_ON_STARTUP"


@pytest.mark.parametrize(("setting", "migrate"), [(None, True), ("", True), ("true", True), ("false", False)])
def test_distroless_startup_migration(setting: str | None, migrate: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(_SWITCH, raising=False)
    if setting is not None:
        monkeypatch.setenv(_SWITCH, setting)

    with patch.object(subprocess, "run") as run, patch.object(os, "execv") as launch:
        runpy.run_path(str(_ROOT / "scripts/distroless-entrypoint.py"), run_name="__main__")

    if migrate:
        run.assert_called_once_with([sys.executable, "-m", "app.db.migrate", "upgrade"], check=True)
    else:
        run.assert_not_called()
    launch.assert_called_once_with(
        sys.executable, [sys.executable, "-m", "app.cli", "--host", "0.0.0.0", "--port", "2455"]
    )
    assert os.environ[_SWITCH] == "false"


@pytest.mark.parametrize("name", ["Dockerfile", "Dockerfile.distroless"])
def test_runtime_image_packaging(name: str) -> None:
    dockerfile = (_ROOT / name).read_text()
    assert "--extra metrics --extra tracing" in dockerfile
    assert "/usr/local/bin/pip3.*" in dockerfile
    assert "--chmod=a=rX" not in dockerfile
    assert "chmod -R a+rX,go-w" in dockerfile
    assert " scripts scripts" not in dockerfile
    if name.endswith(".distroless"):
        assert "legacy.so" in dockerfile
        assert "find /staged-app -type f ! -perm -0004" in dockerfile
    else:
        assert "openssl-provider-legacy" in dockerfile


def test_rust_build_output_is_excluded_from_image_context() -> None:
    assert "target/" in (_ROOT / ".dockerignore").read_text().splitlines()
