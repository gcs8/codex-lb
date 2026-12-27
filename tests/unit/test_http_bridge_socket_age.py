"""Idle bridge sockets are replaced before upstream's 60-minute limit."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import deque
from contextlib import nullcontext
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock

import pytest

from app.core.utils.request_id import reset_request_scope_id, set_request_scope_id
from app.modules.proxy import service as proxy_service
from app.modules.proxy._service.http_bridge import helpers as bridge_helpers
from tests.unit.test_proxy_http_bridge import _make_app_settings, _make_bridge_session

pytestmark = pytest.mark.unit

_AGE_LIMIT = bridge_helpers._HTTP_BRIDGE_MAX_CONNECTION_AGE_SECONDS


def _service() -> Any:
    return proxy_service.ProxyService(cast(Any, nullcontext()))


def _request(name: str, *, response_id: str | None = None, draining: bool = False) -> Any:
    return proxy_service._WebSocketRequestState(
        request_id=name,
        response_id=response_id,
        model="gpt-5.4",
        service_tier=None,
        reasoning_effort=None,
        api_key_reservation=None,
        started_at=time.monotonic(),
        awaiting_response_created=False,
        event_queue=asyncio.Queue(),
        request_text=json.dumps({"type": "response.create", "model": "gpt-5.4", "input": name}),
        transport="http",
        skip_request_log=True,
        draining_until_terminal=draining,
    )


def _register(service: Any, name: str, *, age: float, **kwargs: Any) -> Any:
    session = _make_bridge_session(key_value=name, **kwargs)
    now = time.monotonic()
    session.connected_at = now - age
    session.last_used_at = now
    service._http_bridge_sessions[session.key] = session
    return session


async def _drain(service: Any) -> None:
    while service._background_cleanup_tasks:
        await asyncio.gather(*list(service._background_cleanup_tasks))


@pytest.mark.asyncio
async def test_sweep_retires_only_the_aged_idle_socket(caplog: pytest.LogCaptureFixture) -> None:
    service = _service()
    aged = _register(service, "aged", age=_AGE_LIMIT + 1)
    young = _register(service, "young", age=_AGE_LIMIT - 60)
    unknown = _register(service, "unknown", age=0)
    unknown.connected_at = None

    with caplog.at_level(logging.INFO):
        assert await service.prune_idle_http_bridge_sessions() == 1
    await _drain(service)

    assert list(service._http_bridge_sessions.values()) == [young, unknown]
    assert "reason=websocket_max_connection_age" in caplog.text
    cast(AsyncMock, aged.upstream.close).assert_awaited()


@pytest.mark.asyncio
async def test_aged_socket_with_work_is_never_retired() -> None:
    service = _service()
    age = _AGE_LIMIT + 1
    _register(service, "pending", age=age, pending_requests=deque([_request("pending")]))
    _register(service, "queued", age=age, queued_request_count=1)
    _register(service, "waiter", age=age).admission_waiter_count = 1
    _register(service, "reserved", age=age).unanchored_reservation_id = "scope"
    _register(service, "handoff", age=age).handoff_in_progress = True
    # The client left, but upstream is still producing the reply.
    _register(service, "draining", age=age, pending_requests=deque([_request("draining", draining=True)]))

    assert await service.prune_idle_http_bridge_sessions() == 0
    assert len(service._http_bridge_sessions) == 6


def _stub_lookup(service: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "_claim_durable_http_bridge_session", AsyncMock())
    monkeypatch.setattr(service, "_refresh_durable_http_bridge_session", AsyncMock())
    monkeypatch.setattr(proxy_service, "get_settings", lambda: _make_app_settings())
    monkeypatch.setattr(proxy_service, "_http_bridge_should_wait_for_registration", AsyncMock(return_value=False))
    monkeypatch.setattr(proxy_service, "_http_bridge_owner_instance", AsyncMock(return_value="instance-a"))
    monkeypatch.setattr(
        proxy_service, "_active_http_bridge_instance_ring", AsyncMock(return_value=("instance-a", ("instance-a",)))
    )


async def _look_up(service: Any, name: str, *, previous_response_id: str | None = None) -> Any:
    return await service._get_or_create_http_bridge_session(
        proxy_service._HTTPBridgeSessionKey("session_header", name, None),
        headers={"x-codex-session-id": name},
        affinity=proxy_service._AffinityPolicy(key=name, kind=proxy_service.StickySessionKind.CODEX_SESSION),
        api_key=None,
        request_model="gpt-5.2",
        idle_ttl_seconds=120.0,
        max_sessions=1,
        previous_response_id=previous_response_id,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("registers", [True, False])
async def test_aged_socket_is_kept_for_requests_that_were_given_it(
    monkeypatch: pytest.MonkeyPatch, registers: bool
) -> None:
    service = _service()
    _stub_lookup(service, monkeypatch)
    session = _register(service, "given", age=_AGE_LIMIT - 60)
    waiters_seen: list[int] = []

    async def stop_after_registration(*_args: Any, **_kwargs: Any) -> bool:
        waiters_seen.append(session.admission_waiter_count)
        raise RuntimeError("stop after registration")

    monkeypatch.setattr(service, "_http_bridge_precreated_retry_allowed", stop_after_registration)

    async def take(scope: str) -> None:
        token = set_request_scope_id(scope)
        try:
            assert await _look_up(service, "given", previous_response_id="resp-1") is session
        finally:
            reset_request_scope_id(token)

    async def submit(scope: str) -> None:
        token = set_request_scope_id(scope)
        try:
            request = _request(scope)
            with pytest.raises(RuntimeError, match="stop after registration"):
                await service._submit_http_bridge_request(
                    session, request_state=request, text_data=request.request_text, queue_limit=8
                )
        finally:
            reset_request_scope_id(token)

    await take("first")
    session.connected_at -= 120
    # Reuse past the limit must not end the protection of either request.
    await take("second")
    assert await service.prune_idle_http_bridge_sessions() == 0

    if registers:
        await submit("first")
        assert await service.prune_idle_http_bridge_sessions() == 0
        await submit("second")
        assert waiters_seen == [1, 1]
    else:
        for scope in session.handed_out:
            session.handed_out[scope] -= bridge_helpers._HTTP_BRIDGE_CONNECTION_AGE_HANDOFF_GRACE_SECONDS

    assert await service.prune_idle_http_bridge_sessions() == 1
    await _drain(service)


@pytest.mark.asyncio
@pytest.mark.parametrize("settlement_fails", [False, True])
async def test_aged_socket_is_kept_until_the_final_reply_is_settled(
    monkeypatch: pytest.MonkeyPatch, settlement_fails: bool
) -> None:
    service = _service()
    request = _request("settling", response_id="resp-settling")
    session = _register(
        service, "settling", age=_AGE_LIMIT + 1, pending_requests=deque([request]), queued_request_count=1
    )
    entered, release = asyncio.Event(), asyncio.Event()

    async def slow_finalize(*_args: Any, **_kwargs: Any) -> None:
        entered.set()
        await release.wait()
        if settlement_fails:
            raise RuntimeError("settlement failed")

    monkeypatch.setattr(service, "_register_http_bridge_previous_response_id", AsyncMock(return_value=True))
    monkeypatch.setattr(service, "_release_websocket_request_state_reservation", AsyncMock())
    monkeypatch.setattr(service, "_finalize_websocket_request_state", slow_finalize)
    completed = {
        "type": "response.completed",
        "response": {"id": "resp-settling", "object": "response", "status": "completed", "output": []},
    }
    settling = asyncio.create_task(service._process_http_bridge_upstream_text(session, json.dumps(completed)))
    await asyncio.wait_for(entered.wait(), timeout=1.0)

    assert not session.pending_requests
    assert await service.prune_idle_http_bridge_sessions() == 0

    release.set()
    results = await asyncio.wait_for(asyncio.gather(settling, return_exceptions=True), timeout=1.0)
    assert isinstance(results[0], RuntimeError) is settlement_fails
    assert session.active_terminal_settlement_count == 0
    assert await service.prune_idle_http_bridge_sessions() == 1
    await _drain(service)


@pytest.mark.asyncio
@pytest.mark.parametrize("pruned_by_sweep", [False, True])
async def test_full_registry_waits_for_the_aged_socket_to_close(
    monkeypatch: pytest.MonkeyPatch, pruned_by_sweep: bool
) -> None:
    service = _service()
    aged = _register(service, "aged", age=_AGE_LIMIT + 1)
    release_close = asyncio.Event()
    events: list[str] = []

    async def slow_close() -> None:
        await release_close.wait()
        events.append("closed")

    aged.upstream = cast(Any, SimpleNamespace(close=slow_close))
    key = proxy_service._HTTPBridgeSessionKey("session_header", "fresh", None)
    replacement = _make_bridge_session(key=key)

    async def fake_create(*_args: Any, **_kwargs: Any) -> Any:
        events.append("created")
        return replacement

    monkeypatch.setattr(service, "_create_http_bridge_session", fake_create)
    _stub_lookup(service, monkeypatch)
    if pruned_by_sweep:
        assert await service.prune_idle_http_bridge_sessions() == 1

    admission = asyncio.create_task(_look_up(service, "fresh"))
    await asyncio.sleep(0.05)
    assert not admission.done()
    release_close.set()

    assert await asyncio.wait_for(admission, timeout=1.0) is replacement
    assert events == ["closed", "created"]
    await _drain(service)


@pytest.mark.asyncio
async def test_reader_failure_does_not_wait_for_itself(caplog: pytest.LogCaptureFixture) -> None:
    service = _service()
    session = _register(service, "reader-failure", age=0)
    session.upstream = cast(
        Any, SimpleNamespace(receive=AsyncMock(side_effect=RuntimeError("socket lost")), close=AsyncMock())
    )

    started_at = time.monotonic()
    reader = session.upstream_reader = service._spawn_http_bridge_upstream_reader(session)
    await asyncio.wait_for(reader, timeout=5.0)

    assert time.monotonic() - started_at < bridge_helpers._TASK_CANCEL_TIMEOUT_SECONDS
    assert "Timed out waiting for http bridge upstream reader cancellation" not in caplog.text
    assert session.upstream_reader is None
    assert session.key not in service._http_bridge_sessions
    cast(AsyncMock, session.upstream.close).assert_awaited_once()


@pytest.mark.asyncio
async def test_poisoned_anchor_retirement_releases_the_reader_slot(monkeypatch: pytest.MonkeyPatch) -> None:
    service = _service()
    session = _register(
        service, "poisoned", age=0, pending_requests=deque([_request("poisoned")]), queued_request_count=1
    )
    session.admission_waiter_count = 1
    session.upstream_reader = asyncio.current_task()
    monkeypatch.setattr(
        service, "_record_http_bridge_retry_circuit_failure_for_attempt_selection", AsyncMock(return_value=3)
    )
    monkeypatch.setattr(
        service, "_http_bridge_effective_anchor_poison_detail", AsyncMock(return_value="stream_incomplete")
    )
    monkeypatch.setattr(service, "_http_bridge_poison_anchor_clear_owed", AsyncMock(return_value=("episode", None)))
    monkeypatch.setattr(service, "_http_bridge_mark_poison_anchor_cleared", AsyncMock())
    monkeypatch.setattr(
        "app.modules.proxy._service.http_bridge.upstream_events._abandon_durable_http_bridge_continuity",
        AsyncMock(return_value=True),
    )
    readers_seen: list[Any] = []

    async def retire(target: Any, **_kwargs: Any) -> None:
        readers_seen.append(target.upstream_reader)

    monkeypatch.setattr(service, "_retire_stale_pending_http_bridge_session", retire)

    await service._fail_http_bridge_reader_and_maybe_retire(
        session, error_code="stream_incomplete", error_message="closed"
    )

    assert readers_seen == [None]


@pytest.mark.asyncio
async def test_closing_all_sessions_waits_for_a_running_reader_retirement(monkeypatch: pytest.MonkeyPatch) -> None:
    service = _service()
    session = _register(service, "closing", age=0)
    session.upstream = cast(
        Any, SimpleNamespace(receive=AsyncMock(side_effect=RuntimeError("socket lost")), close=AsyncMock())
    )
    started, release = asyncio.Event(), asyncio.Event()

    async def slow_retire(*_args: Any, **_kwargs: Any) -> None:
        started.set()
        await release.wait()

    monkeypatch.setattr(service, "_retire_stale_pending_http_bridge_session", slow_retire)
    reader = session.upstream_reader = service._spawn_http_bridge_upstream_reader(session)
    await asyncio.wait_for(started.wait(), timeout=1.0)

    closing = asyncio.create_task(service.close_all_http_bridge_sessions())
    await asyncio.sleep(0.05)
    assert not closing.done()

    release.set()
    assert await asyncio.wait_for(closing, timeout=1.0) is True
    await asyncio.wait_for(reader, timeout=1.0)
