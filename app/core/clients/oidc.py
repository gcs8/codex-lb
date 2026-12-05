"""OIDC transport with validated public destinations and the provider's original TLS identity."""

from __future__ import annotations

import asyncio
import ipaddress
import socket
import ssl
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager

import aiohttp
from aiohttp.abc import AbstractResolver, ResolveResult
from aiohttp.client_proto import ResponseHandler
from aiohttp.helpers import get_env_proxy_for_url
from aiohttp.tracing import Trace
from python_socks import ProxyError
from python_socks.async_.asyncio import Proxy
from yarl import URL

from app.core.clients.http import _shared_ssl_context, _socks_proxy_url
from app.core.config.settings import get_settings


class _PinnedAddressResolver(AbstractResolver):
    """Serve only the pre-validated public addresses for one OIDC host."""

    def __init__(self, hostname: str, addresses: Sequence[str]) -> None:
        self._hostname = hostname.casefold()
        self._addresses = tuple(addresses)

    async def resolve(
        self,
        host: str,
        port: int = 0,
        family: int = socket.AF_INET,
    ) -> list[ResolveResult]:
        if host.casefold() != self._hostname:
            raise OSError(f"Unexpected OIDC host: {host}")
        results: list[ResolveResult] = []
        for address in self._addresses:
            ip = ipaddress.ip_address(address)
            addr_family = socket.AF_INET6 if ip.version == 6 else socket.AF_INET
            if family not in (socket.AF_UNSPEC, addr_family):
                continue
            results.append(
                {
                    "hostname": host,
                    "host": address,
                    "port": port,
                    "family": addr_family,
                    "proto": socket.IPPROTO_TCP,
                    "flags": socket.AI_NUMERICHOST,
                }
            )
        if not results:
            raise OSError(f"No validated public addresses available for {host}")
        return results

    async def close(self) -> None:
        return None


class _OidcSocksConnector(aiohttp.BaseConnector):
    def __init__(self, proxy_url: str, *, addresses: Sequence[str] = ()) -> None:
        super().__init__()
        self._proxy = Proxy.from_url(proxy_url)
        self._addresses = tuple(addresses)

    async def _create_connection(
        self, req: aiohttp.ClientRequest, traces: list[Trace], timeout: aiohttp.ClientTimeout
    ) -> ResponseHandler:
        # Tunnel to validated public IPs in order. TLS authenticates the original OIDC hostname.
        tls_hostname = req.server_hostname or req.host
        if req.port is None or not tls_hostname:
            raise ValueError("OIDC endpoint requires a port and TLS hostname")
        targets = self._addresses or (req.host,)
        last_error: BaseException | None = None
        sock = None
        for target in targets:
            try:
                sock = await self._proxy.connect(target, req.port, timeout=timeout.total)
                break
            except (OSError, ProxyError, asyncio.TimeoutError) as exc:
                last_error = exc
        if sock is None:
            assert last_error is not None
            raise last_error
        try:
            _, protocol = await asyncio.get_running_loop().create_connection(
                self._factory, sock=sock, ssl=_shared_ssl_context(), server_hostname=tls_hostname
            )
            return protocol
        except BaseException:
            sock.close()
            raise


class _OidcHttpProxyConnector(aiohttp.TCPConnector):
    """Tunnel HTTPS CONNECT through an HTTP proxy using only validated public IPs."""

    def __init__(self, *, addresses: Sequence[str], ssl: ssl.SSLContext | bool = True) -> None:
        super().__init__(ssl=ssl)
        self._addresses = tuple(addresses)

    async def _create_proxy_connection(
        self, req: aiohttp.ClientRequest, traces: list[Trace], timeout: aiohttp.ClientTimeout
    ) -> tuple[asyncio.BaseTransport, ResponseHandler]:
        if not self._addresses:
            return await super()._create_proxy_connection(req, traces, timeout)
        original_url = req.url
        original_server_hostname = req.server_hostname
        tls_hostname = original_server_hostname or original_url.raw_host
        if not tls_hostname:
            raise ValueError("OIDC endpoint requires a TLS hostname")
        last_error: BaseException | None = None
        try:
            req.server_hostname = tls_hostname
            for address in self._addresses:
                req.url = original_url.with_host(address)
                try:
                    return await super()._create_proxy_connection(req, traces, timeout)
                except aiohttp.ClientHttpProxyError as exc:
                    last_error = exc
        finally:
            req.url = original_url
            req.server_hostname = original_server_hostname
        assert last_error is not None
        raise last_error


@asynccontextmanager
async def oidc_http_session(
    original_url: str,
    *,
    addresses: Sequence[str] = (),
) -> AsyncIterator[aiohttp.ClientSession]:
    socks_url = _socks_proxy_url(get_settings().upstream_websocket_proxy_env())
    proxy_url = None
    proxy_auth = None
    connector: aiohttp.BaseConnector
    parsed = URL(original_url)
    if socks_url:
        connector = _OidcSocksConnector(socks_url, addresses=addresses)
    else:
        # Evaluate NO_PROXY against the provider hostname before connecting to validated IPs.
        try:
            proxy_url, proxy_auth = await asyncio.to_thread(get_env_proxy_for_url, parsed)
        except LookupError:
            pass
        if proxy_url is not None:
            connector = _OidcHttpProxyConnector(addresses=addresses, ssl=_shared_ssl_context())
        elif addresses and parsed.raw_host:
            connector = aiohttp.TCPConnector(
                ssl=_shared_ssl_context(),
                resolver=_PinnedAddressResolver(parsed.raw_host, addresses),
                family=socket.AF_UNSPEC,
                use_dns_cache=False,
            )
        else:
            connector = aiohttp.TCPConnector(ssl=_shared_ssl_context())
    async with aiohttp.ClientSession(
        connector=connector,
        proxy=proxy_url,
        proxy_auth=proxy_auth,
        trust_env=False,
        cookie_jar=aiohttp.DummyCookieJar(),
    ) as session:
        yield session
