from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from app import __version__
from app.modules.runtime import api as runtime_api
from app.modules.runtime.service import RuntimeVersionService

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_runtime_version_endpoint_returns_camel_case_update_payload(async_client, monkeypatch, tmp_path) -> None:
    build_version_file = tmp_path / "BUILD_VERSION"
    build_version_file.write_text("fork-e63e364cf698\n", encoding="utf-8")
    service = RuntimeVersionService(current_version="1.19.0", build_version_file=build_version_file)
    monkeypatch.setattr(runtime_api, "get_runtime_version_service", lambda: service)
    monkeypatch.setattr(service, "_fetch_latest_release_version", AsyncMock(return_value="1.20.0"))

    response = await async_client.get("/api/runtime/version")

    assert response.status_code == 200
    payload = response.json()
    checked_at = payload.pop("checkedAt")
    assert isinstance(checked_at, str) and checked_at.endswith("Z")
    assert payload == {
        "currentVersion": "fork-e63e364cf698",
        "latestVersion": "1.20.0",
        "updateAvailable": True,
        "source": "github",
        "releaseUrl": "https://github.com/Soju06/codex-lb/releases/latest",
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("identity", "expected"),
    [("fork-e63e364cf698", "fork-e63e364cf698"), (" ", __version__), (None, __version__)],
)
async def test_runtime_version_endpoint_reports_image_or_package_version(
    async_client, monkeypatch, tmp_path, identity, expected
) -> None:
    build_version_file = tmp_path / "BUILD_VERSION"
    if identity is not None:
        build_version_file.write_text(identity, encoding="utf-8")
    service = RuntimeVersionService(build_version_file=build_version_file)
    monkeypatch.setattr(runtime_api, "get_runtime_version_service", lambda: service)
    monkeypatch.setattr(service, "_fetch_latest_release_version", AsyncMock(side_effect=TimeoutError))

    response = await async_client.get("/api/runtime/version")

    assert response.status_code == 200
    payload = response.json()
    checked_at = payload.pop("checkedAt")
    assert isinstance(checked_at, str) and checked_at.endswith("Z")
    assert payload == {
        "currentVersion": expected,
        "latestVersion": None,
        "updateAvailable": False,
        "source": None,
        "releaseUrl": "https://github.com/Soju06/codex-lb/releases/latest",
    }


@pytest.mark.asyncio
async def test_runtime_version_endpoint_requires_dashboard_auth_for_remote_clients(app_instance) -> None:
    async with app_instance.router.lifespan_context(app_instance):
        transport = ASGITransport(app=app_instance, client=("203.0.113.11", 50001))
        async with AsyncClient(transport=transport, base_url="http://lb.example") as remote_client:
            response = await remote_client.get("/api/runtime/version")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "bootstrap_required"
