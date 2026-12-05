from __future__ import annotations

from typing import Any, cast

from fastapi import FastAPI
from starlette.requests import HTTPConnection
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.auth.dashboard_mode import DashboardAuthMode
from app.core.config.settings import get_settings
from app.core.request_locality import is_trusted_proxy_source, parse_trusted_proxy_networks
from app.core.socket_peer import raw_socket_peer_host


class DashboardAuthProxyHeaderSanitizerMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        settings = get_settings()
        self._enabled = settings.dashboard_auth_mode == DashboardAuthMode.TRUSTED_HEADER
        self._trust_proxy_headers = settings.firewall_trust_proxy_headers
        self._trusted_proxy_networks = parse_trusted_proxy_networks(settings.firewall_trusted_proxy_cidrs)
        self._trusted_header_names = {
            name.lower().encode("latin-1")
            for name in (settings.dashboard_auth_proxy_header, settings.dashboard_auth_proxy_groups_header)
        }

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not self._enabled or scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        client_host = raw_socket_peer_host(HTTPConnection(scope))
        if (
            self._trust_proxy_headers
            and client_host
            and is_trusted_proxy_source(client_host, self._trusted_proxy_networks)
        ):
            await self.app(scope, receive, send)
            return

        headers = cast(list[tuple[bytes, bytes]], scope.get("headers", []))
        scrubbed = [(name, value) for name, value in headers if name.lower() not in self._trusted_header_names]
        if len(scrubbed) != len(headers):
            scope = {**scope, "headers": scrubbed}
        await self.app(scope, receive, send)


def add_dashboard_auth_proxy_middleware(app: FastAPI) -> None:
    app.add_middleware(cast(Any, DashboardAuthProxyHeaderSanitizerMiddleware))


__all__ = ["add_dashboard_auth_proxy_middleware", "DashboardAuthProxyHeaderSanitizerMiddleware"]
