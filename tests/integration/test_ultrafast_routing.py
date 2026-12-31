from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from types import SimpleNamespace
from typing import Any, cast

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from app.core.clients import proxy, proxy_websocket
from app.core.config.settings import get_settings
from app.core.openai.model_registry import get_model_registry
from app.dependencies import get_proxy_service_for_app
from app.modules.proxy._service.http_bridge.helpers import _http_bridge_compatible
from tests.integration.off_loop_test_client import off_loop_test_client
from tests.integration.test_api_keys_api import _import_account

pytestmark = pytest.mark.integration


@pytest.fixture
async def subscription_wire(monkeypatch):
    received = []
    terminal_response: dict[str, Any] = {"id": "resp_local", "status": "completed", "output": []}
    terminal: dict[str, Any] = {"type": "response.completed", "response": terminal_response}

    async def respond(request):
        def record(payload):
            received.append(
                (request.headers.get("chatgpt-account-id"), request.headers.get("x-codex-routing-hint"), payload)
            )

        if request.method == "GET":
            socket = web.WebSocketResponse()
            await socket.prepare(request)
            async for message in socket:
                record(json.loads(message.data))
                response = {**terminal_response, "id": f"resp_local_{len(received)}"}
                await socket.send_json({"type": "response.created", "response": {**response, "status": "in_progress"}})
                await socket.send_json({**terminal, "response": response})
            return socket
        record(await request.json())
        output = {
            "id": "msg_local",
            "type": "message",
            "role": "assistant",
            "status": "completed",
            "content": [{"type": "output_text", "text": "summary"}],
        }
        item = {"type": "response.output_item.done", "output_index": 0, "item": output}
        return web.Response(
            text=f"data: {json.dumps(item)}\n\ndata: {json.dumps(terminal)}\n\n", content_type="text/event-stream"
        )

    upstream = web.Application()
    upstream.router.add_route("*", "/backend-api/codex/responses", respond)
    async with TestServer(upstream) as server:
        monkeypatch.setattr(get_settings(), "upstream_base_url", str(server.make_url("/backend-api")))
        monkeypatch.setattr(proxy, "discover_native_egress_client", lambda: None)
        monkeypatch.setattr(proxy_websocket, "discover_native_egress_client", lambda: None)
        yield received


async def _import_plan(client, plan):
    return await _import_account(client, f"sub-{plan}", f"{plan}@example.invalid", plan_type=plan)


@pytest.mark.parametrize("path", ["/v1/responses", "/backend-api/codex/responses", "/v1/chat/completions"])
async def test_gpt_6_3_astra_fast_alias_reaches_upstream_as_canonical_priority(async_client, subscription_wire, path):
    await _import_plan(async_client, "pro")
    settings = await async_client.put("/api/settings", json={"upstreamStreamTransport": "http"})
    assert settings.status_code == 200
    body = {"messages": [{"role": "user", "content": "hello"}]} if path.endswith("completions") else {"input": "hello"}

    response = await async_client.post(path, json={"model": "gpt-6.3-astra-fast", "instructions": "hello", **body})

    assert response.status_code == 200, response.text
    [(_account, _hint, sent)] = subscription_wire
    assert (sent["model"], sent["service_tier"]) == ("gpt-6.3-astra", "priority")


async def test_gpt_6_3_astra_fast_alias_over_websocket(async_client, app_instance, subscription_wire):
    await _import_plan(async_client, "pro")
    settings = await async_client.put(
        "/api/settings", json={"apiKeyAuthEnabled": True, "upstreamStreamTransport": "websocket"}
    )
    assert settings.status_code == 200
    key = await async_client.post("/api/api-keys/", json={"name": "fast-alias-test"})
    assert key.status_code == 200, key.text
    headers = {"Authorization": f"Bearer {key.json()['key']}"}

    async with off_loop_test_client(app_instance, client=("127.0.0.1", 50000)) as client:

        def exchange():
            with client.websocket_connect("/backend-api/codex/responses", headers=headers) as socket:
                socket.send_json(
                    {
                        "type": "response.create",
                        "model": "gpt-6.3-astra-fast",
                        "input": "hello",
                        "instructions": "hello",
                    }
                )
                assert socket.receive_json()["type"] == "response.created"
                return socket.receive_json()

        event = await asyncio.wait_for(asyncio.to_thread(exchange), timeout=12)

    assert event["type"] == "response.completed", event
    [(_account, _hint, sent)] = subscription_wire
    assert (sent["model"], sent["service_tier"]) == ("gpt-6.3-astra", "priority")


@pytest.mark.parametrize(
    ("path", "source"),
    [
        ("/v1/responses", "alias"),
        ("/backend-api/codex/responses", "body"),
        ("/v1/chat/completions", "alias"),
        ("/v1/responses/compact", "key"),
        ("/v1/responses", "ws-key"),
        ("/backend-api/codex/responses", "ws-alias"),
    ],
)
async def test_ultrafast_ingress_selects_subscription_and_sends_routing_hint(
    async_client, app_instance, subscription_wire, path, source
):
    plus = await _import_plan(async_client, "plus")
    promax = await _import_plan(async_client, "promax")
    model = "gpt-6.2-sol"
    selected_account = "sub-promax"
    if source == "body":
        registry = get_model_registry()
        standard = replace(registry.get_models_with_fallback()["gpt-6-astra"], slug=model, raw={})
        ultra = replace(standard, raw={"service_tiers": [{"id": "ultrafast"}]})
        await registry.update(
            {"plus": [ultra], "promax": [standard]},
            per_account_results={plus: ("plus", [ultra]), promax: ("promax", [standard])},
            active_account_plans={plus: "plus", promax: "promax"},
        )
        # An account added after discovery has no tier evidence.
        await _import_plan(async_client, "pro")
        selected_account = "sub-plus"
    settings = await async_client.put(
        "/api/settings",
        json={
            "apiKeyAuthEnabled": True,
            "upstreamStreamTransport": "websocket" if source.startswith("ws") else "http",
            "prohibitFastMode": True,
        },
    )
    assert settings.status_code == 200
    key_data = {"name": "ultrafast-test"}
    if source.endswith("key"):
        key_data["enforcedServiceTier"] = "ultrafast"
    result = await async_client.post("/api/api-keys/", json=key_data)
    assert result.status_code == 200, result.text
    headers = {"Authorization": f"Bearer {result.json()['key']}"}
    payload = {
        "model": model + "-ultrafast" if source.endswith("alias") else model,
        "input": "hello",
        "instructions": "hello",
    }
    if source == "body":
        payload["service_tier"] = "ultrafast"
    if path.endswith("completions"):
        payload.pop("input")
        payload["messages"] = [{"role": "user", "content": "hello"}]
    if source.startswith("ws"):
        async with off_loop_test_client(app_instance, client=("127.0.0.1", 50000)) as client:

            def exchange():
                with client.websocket_connect(path, headers=headers) as socket:
                    if source == "ws-alias":
                        socket.send_json({"type": "response.create", **payload, "model": model})
                        assert socket.receive_json()["type"] == "response.created"
                        assert socket.receive_json()["type"] == "response.completed"
                    socket.send_json({"type": "response.create", **payload})
                    assert socket.receive_json()["type"] == "response.created"
                    return socket.receive_json()

            event = await asyncio.wait_for(asyncio.to_thread(exchange), timeout=12)
        assert event["type"] == "response.completed", event
    else:
        response = await async_client.post(path, json=payload, headers=headers)
        assert response.status_code == 200, response.text
    if source == "ws-alias":
        _, first_hint, first_body = subscription_wire.pop(0)
        assert first_hint == f"model={model}"
        assert "service_tier" not in first_body
    assert len(subscription_wire) == 1
    selected, hint, body = subscription_wire[0]
    assert (selected, hint, body["model"], body["service_tier"]) == (
        selected_account,
        f"model={model};tier=ultrafast",
        model,
        "ultrafast",
    )


@pytest.mark.parametrize("catalog", ["bootstrap", "unsupported", "unindexed-account"])
async def test_enforced_ultrafast_refuses_unentitled_pool(async_client, subscription_wire, catalog):
    account_id = await _import_plan(async_client, "pro")
    model = "gpt-6-astra"
    if catalog != "bootstrap":
        registry = get_model_registry()
        standard = replace(registry.get_models_with_fallback()[model], raw={})
        catalog_account = account_id
        if catalog == "unindexed-account":
            standard = replace(standard, raw={"service_tiers": [{"id": "ultrafast"}]})
            catalog_account = "another-pro-account"
        await registry.update(
            {"pro": [standard]},
            per_account_results={catalog_account: ("pro", [standard])},
            active_account_plans={catalog_account: "pro"},
        )
    settings = await async_client.put("/api/settings", json={"apiKeyAuthEnabled": True})
    assert settings.status_code == 200
    key = await async_client.post("/api/api-keys/", json={"name": "strict", "enforcedServiceTier": "ultrafast"})
    response = await async_client.post(
        "/v1/responses",
        json={"model": model, "input": "hello"},
        headers={"Authorization": f"Bearer {key.json()['key']}"},
    )
    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "no_plan_support_for_model"
    assert subscription_wire == []


def test_http_bridge_rejects_ultrafast_reuse_across_tier_or_case_changes():
    plus_session = cast(
        Any,
        SimpleNamespace(
            account=SimpleNamespace(id="plus-1", plan_type="plus"),
            request_model="gpt-6-astra",
            request_service_tier=None,
        ),
    )
    promax_ultrafast_session = cast(
        Any,
        SimpleNamespace(
            account=SimpleNamespace(id="promax-1", plan_type="promax"),
            request_model="gpt-6-astra",
            request_service_tier="ultrafast",
        ),
    )

    assert _http_bridge_compatible(plus_session, "gpt-6-astra", "Ultrafast") is False
    assert _http_bridge_compatible(plus_session, "gpt-6-astra", "ultrafast") is False
    assert _http_bridge_compatible(promax_ultrafast_session, "gpt-6-astra", None) is False
    assert _http_bridge_compatible(promax_ultrafast_session, "gpt-6-astra", "priority") is False
    assert _http_bridge_compatible(promax_ultrafast_session, "gpt-6-astra", "Ultrafast") is True
    assert _http_bridge_compatible(promax_ultrafast_session, "gpt-6.2-sol", "ultrafast") is False


async def test_http_bridge_anchored_session_reconnects_on_ultrafast_tier_switch(
    app_instance, async_client, subscription_wire, monkeypatch
):
    await _import_plan(async_client, "promax")
    model = "gpt-6-astra"
    monkeypatch.setattr(get_settings(), "http_responses_session_bridge_enabled", True)
    try:
        first = await async_client.post(
            "/backend-api/codex/responses",
            json={"model": model, "input": "turn 1", "stream": True},
            headers={"session_id": "sess-ultrafast-switch"},
        )
        assert first.status_code == 200, first.text
        turn_state = first.headers.get("x-codex-turn-state")
        assert turn_state

        second = await async_client.post(
            "/backend-api/codex/responses",
            json={"model": model, "input": "turn 2", "service_tier": "Ultrafast", "stream": True},
            headers={"session_id": "sess-ultrafast-switch", "x-codex-turn-state": turn_state},
        )
        assert second.status_code == 200, second.text
        turn_state_2 = second.headers.get("x-codex-turn-state") or turn_state

        third = await async_client.post(
            "/backend-api/codex/responses",
            json={"model": model, "input": "turn 3", "stream": True},
            headers={"session_id": "sess-ultrafast-switch", "x-codex-turn-state": turn_state_2},
        )
        assert third.status_code == 200, third.text

        assert [(acc, hint) for acc, hint, _ in subscription_wire] == [
            ("sub-promax", f"model={model}"),
            ("sub-promax", f"model={model};tier=ultrafast"),
            ("sub-promax", f"model={model}"),
        ]
    finally:
        await get_proxy_service_for_app(app_instance).close_all_http_bridge_sessions()
