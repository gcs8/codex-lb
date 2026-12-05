"""OIDC transport with a public destination and the provider's original TLS identity."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import aiohttp
from aiohttp.client_proto import ResponseHandler
from aiohttp.helpers import get_env_proxy_for_url
from aiohttp.tracing import Trace
from python_socks.async_.asyncio import Proxy
from yarl import URL

from app.core.clients.http import _shared_ssl_context, _socks_proxy_url
from app.core.config.settings import get_settings


class _OidcSocksConnector(aiohttp.BaseConnector):
    def __init__(self, proxy_url: str) -> None:
        super().__init__()
        self._proxy = Proxy.from_url(proxy_url)

    async def _create_connection(
        self, req: aiohttp.ClientRequest, traces: list[Trace], timeout: aiohttp.ClientTimeout
    ) -> ResponseHandler:
        # The tunnel uses the validated IP. TLS authenticates the original OIDC hostname.
        if req.port is None or not req.server_hostname:
            raise ValueError("OIDC endpoint requires a port and TLS hostname")
        sock = await self._proxy.connect(req.host, req.port, timeout=timeout.total)
        try:
            _, protocol = await asyncio.get_running_loop().create_connection(
                self._factory, sock=sock, ssl=_shared_ssl_context(), server_hostname=req.server_hostname
            )
            return protocol
        except BaseException:
            sock.close()
            raise


@asynccontextmanager
async def oidc_http_session(original_url: str) -> AsyncIterator[aiohttp.ClientSession]:
    socks_url = _socks_proxy_url(get_settings().upstream_websocket_proxy_env())
    proxy_url = None
    proxy_auth = None
    connector: aiohttp.BaseConnector
    if socks_url:
        connector = _OidcSocksConnector(socks_url)
    else:
        # Evaluate NO_PROXY against the provider hostname before pinning the request URL.
        try:
            proxy_url, proxy_auth = await asyncio.to_thread(get_env_proxy_for_url, URL(original_url))
        except LookupError:
            pass
        connector = aiohttp.TCPConnector(ssl=_shared_ssl_context())
    async with aiohttp.ClientSession(
        connector=connector,
        proxy=proxy_url,
        proxy_auth=proxy_auth,
        trust_env=False,
        cookie_jar=aiohttp.DummyCookieJar(),
    ) as session:
        yield session
