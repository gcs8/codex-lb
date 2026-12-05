from __future__ import annotations

import base64
from typing import cast

import pytest

import app.core.clients.proxy as proxy_module


class FakeContent:
    def __init__(self, chunks: list[bytes]) -> None:
        self._chunks = chunks

    async def iter_chunked(self, size: int):
        for chunk in self._chunks:
            yield chunk


class FakeResponse:
    def __init__(self, status: int, headers: dict[str, str], chunks: list[bytes]) -> None:
        self.status = status
        self.headers = headers
        self.content = FakeContent(chunks)

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


class FakeSession:
    def __init__(self, response: FakeResponse) -> None:
        self._response = response
        self.calls: list[dict[str, object]] = []

    def get(
        self,
        url: str,
        timeout=None,
        allow_redirects: bool = False,
        headers: dict[str, str] | None = None,
        server_hostname: str | None = None,
    ):
        self.calls.append(
            {
                "url": url,
                "headers": headers,
                "server_hostname": server_hostname,
                "allow_redirects": allow_redirects,
            }
        )
        return self._response


@pytest.mark.asyncio
async def test_fetch_image_data_url_success(monkeypatch):
    async def resolve_ips(host: str, *, timeout_seconds: float):
        return ["93.184.216.34"]

    monkeypatch.setattr(proxy_module, "_resolve_global_ips", resolve_ips)
    body = b"abc"
    response = FakeResponse(200, {"Content-Type": "image/png"}, [body])
    session = FakeSession(response)

    data_url = await proxy_module._fetch_image_data_url(
        cast(proxy_module.ImageFetchSession, session),
        "https://example.com/a.png",
        1.0,
    )

    expected = "data:image/png;base64," + base64.b64encode(body).decode("ascii")
    assert data_url == expected
    assert session.calls
    first_call = session.calls[0]
    assert first_call["url"] == "https://93.184.216.34/a.png"
    assert first_call["headers"] == {"Host": "example.com"}
    assert first_call["server_hostname"] == "example.com"


@pytest.mark.asyncio
async def test_fetch_image_data_url_failure_status(monkeypatch):
    async def resolve_ips(host: str, *, timeout_seconds: float):
        return ["93.184.216.34"]

    monkeypatch.setattr(proxy_module, "_resolve_global_ips", resolve_ips)
    response = FakeResponse(404, {"Content-Type": "image/png"}, [b"abc"])
    session = FakeSession(response)

    data_url = await proxy_module._fetch_image_data_url(
        cast(proxy_module.ImageFetchSession, session),
        "https://example.com/a.png",
        1.0,
    )

    assert data_url is None


@pytest.mark.asyncio
async def test_fetch_image_data_url_size_limit(monkeypatch):
    monkeypatch.setattr(proxy_module, "_IMAGE_INLINE_MAX_BYTES", 4)

    async def resolve_ips(host: str, *, timeout_seconds: float):
        return ["93.184.216.34"]

    monkeypatch.setattr(proxy_module, "_resolve_global_ips", resolve_ips)
    response = FakeResponse(200, {"Content-Type": "image/png"}, [b"12345"])
    session = FakeSession(response)

    data_url = await proxy_module._fetch_image_data_url(
        cast(proxy_module.ImageFetchSession, session),
        "https://example.com/a.png",
        1.0,
    )

    assert data_url is None


@pytest.mark.asyncio
async def test_inline_input_image_urls_rewrites_top_level_external_image(monkeypatch):
    async def resolve_ips(host: str, *, timeout_seconds: float):
        return ["93.184.216.34"]

    monkeypatch.setattr(proxy_module, "_resolve_global_ips", resolve_ips)
    response = FakeResponse(200, {"Content-Type": "image/png"}, [b"abc"])
    session = FakeSession(response)

    inlined = await proxy_module._inline_input_image_urls(
        {
            "model": "gpt-5.5",
            "input": [
                {
                    "type": "input_image",
                    "image_url": "https://example.com/a.png",
                }
            ],
        },
        cast(proxy_module.ImageFetchSession, session),
        1.0,
    )

    image_item = cast(dict[str, object], cast(list[object], inlined["input"])[0])
    assert image_item["image_url"] == "data:image/png;base64," + base64.b64encode(b"abc").decode("ascii")


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://example.com/a.png", True),
        ("http://example.com/a.png", False),
        ("https://127.0.0.1/a.png", False),
        ("https://localhost/a.png", False),
        ("https://100.64.0.1/a.png", False),
        ("https://169.254.169.254/a.png", False),
    ],
)
@pytest.mark.asyncio
async def test_is_safe_image_fetch_url(monkeypatch, url: str, expected: bool):
    async def resolve_ips(host: str, *, timeout_seconds: float):
        return ["93.184.216.34"]

    monkeypatch.setattr(proxy_module, "_resolve_global_ips", resolve_ips)
    assert await proxy_module._is_safe_image_fetch_url(url, connect_timeout=1.0) is expected


@pytest.mark.asyncio
async def test_is_safe_image_fetch_url_blocks_resolved_private_ip(monkeypatch):
    async def resolve_none(host: str, *, timeout_seconds: float):
        return None

    monkeypatch.setattr(proxy_module, "_resolve_global_ips", resolve_none)
    assert await proxy_module._is_safe_image_fetch_url("https://example.com/a.png", connect_timeout=1.0) is False


@pytest.mark.asyncio
async def test_fetch_image_data_url_uses_fallback_ip_when_first_fails(monkeypatch):
    async def resolve_ips(host: str, *, timeout_seconds: float):
        return ["2001:db8::1", "93.184.216.34"]

    monkeypatch.setattr(proxy_module, "_resolve_global_ips", resolve_ips)

    class FallbackSession:
        def __init__(self) -> None:
            self.calls: list[dict[str, object]] = []
            self._ok_response = FakeResponse(200, {"Content-Type": "image/png"}, [b"ok"])

        def get(
            self,
            url: str,
            timeout=None,
            allow_redirects: bool = False,
            headers: dict[str, str] | None = None,
            server_hostname: str | None = None,
        ):
            self.calls.append({"url": url, "headers": headers, "server_hostname": server_hostname})
            if "[2001:db8::1]" in url:
                raise proxy_module.aiohttp.ClientError("connect failed")
            return self._ok_response

    session = FallbackSession()
    data_url = await proxy_module._fetch_image_data_url(
        cast(proxy_module.ImageFetchSession, session),
        "https://example.com/a.png",
        1.0,
    )

    assert data_url is not None
    assert len(session.calls) == 2
    assert session.calls[0]["url"] == "https://[2001:db8::1]/a.png"
    assert session.calls[1]["url"] == "https://93.184.216.34/a.png"


@pytest.mark.parametrize(
    "media_type, expected",
    [
        ("", None),
        ("text/plain", None),
        ("image/", None),
        ("image/png,other", None),
        ("Image/PNG; charset=binary", "image/png"),
    ],
)
async def test_image_data_uri_requires_an_image_media_type(monkeypatch, media_type, expected):
    from unittest.mock import AsyncMock

    monkeypatch.setattr(proxy_module, "_resolve_global_ips", AsyncMock(return_value=["192.0.2.9"]))
    session = FakeSession(FakeResponse(200, {"Content-Type": media_type}, [b"abc"]))
    url = await proxy_module._fetch_image_data_url(
        cast(proxy_module.ImageFetchSession, session), "https://image.test/a", 1
    )
    assert url == (f"data:{expected};base64,YWJj" if expected else None)


@pytest.mark.parametrize(
    "count, direct, expected_error",
    [(8, True, None), (9, True, "too_many_image_urls"), (1, False, "image_download_unavailable")],
)
async def test_request_image_count_and_egress_are_checked_before_fetch(monkeypatch, count, direct, expected_error):
    from unittest.mock import AsyncMock

    fetch = AsyncMock(return_value=None)
    monkeypatch.setattr(proxy_module, "_fetch_image_data_url", fetch)
    image = {"type": "input_image", "image_url": "https://image.test/a"}
    result = proxy_module._inline_input_image_urls(
        {"input": [image, {"role": "user", "content": [image] * (count - 1)}]},
        cast(proxy_module.ImageFetchSession, object()),
        1,
        allow_direct_egress=direct,
    )
    if expected_error:
        with pytest.raises(proxy_module.ProxyResponseError) as error:
            await result
        assert error.value.payload["error"]["code"] == expected_error
        fetch.assert_not_awaited()
    else:
        await result
        assert fetch.await_count == count


@pytest.mark.parametrize("operation", ["compact", "stream"])
async def test_routed_responses_require_inline_image_data(monkeypatch, operation):
    from unittest.mock import AsyncMock

    from app.core.upstream_proxy.types import ResolvedProxyEndpoint, ResolvedUpstreamRoute

    route = ResolvedUpstreamRoute("account_bound", "pool", ResolvedProxyEndpoint("ep", "https", "proxy.test", 443))
    payload = {
        "model": "model",
        "instructions": "read",
        "input": [{"role": "user", "content": [{"type": "input_image", "image_url": "https://image.test/a"}]}],
    }
    fetch = AsyncMock()
    monkeypatch.setattr(proxy_module, "_fetch_image_data_url", fetch)
    session = cast(proxy_module.aiohttp.ClientSession, object())
    with pytest.raises(proxy_module.ProxyResponseError) as error:
        if operation == "compact":
            await proxy_module.compact_responses(
                proxy_module.ResponsesCompactRequest.model_validate(payload),
                {},
                "access",
                None,
                session=session,
                route=route,
            )
        else:
            stream = proxy_module.stream_responses(
                proxy_module.ResponsesRequest.model_validate(payload), {}, "access", None, session=session, route=route
            )
            await anext(stream)
    assert error.value.status_code == 400
    assert error.value.local_pre_dispatch_refusal
    fetch.assert_not_awaited()
