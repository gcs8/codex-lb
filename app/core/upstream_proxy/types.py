from __future__ import annotations

import base64
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

_PLAINTEXT_SCHEMES = frozenset({"http", "socks5", "socks5h"})


def sends_plaintext_credentials(scheme: str, *, has_credentials: bool) -> bool:
    """Whether proxy credentials cross the LB-to-proxy hop unencrypted.

    ``http`` (CONNECT ``Proxy-Authorization``) and ``socks5``/``socks5h``
    (username/password sub-negotiation) both send the credential in the clear
    to the proxy server; only an ``https`` proxy encrypts that hop. Such
    endpoints are allowed, but the dashboard surfaces a warning and the
    resolver logs one so operators can move to ``https`` or an IP allowlist.
    """

    return has_credentials and scheme.lower().strip() in _PLAINTEXT_SCHEMES


def _encode_basic_proxy_auth(username: str, password: str) -> str:
    # Preserve aiohttp's Latin-1 encoding wherever it can represent both fields.
    if ":" in username:
        raise ValueError("proxy usernames cannot contain ':'")
    credentials = f"{username}:{password}"
    try:
        raw = credentials.encode("latin1")
    except UnicodeEncodeError:
        raw = credentials.encode("utf-8")
    token = base64.b64encode(raw).decode("ascii")
    return f"Basic {token}"


@dataclass(frozen=True, slots=True)
class ResolvedProxyEndpoint:
    id: str
    scheme: str
    host: str
    port: int
    username: str | None = None
    password: str | None = None

    @property
    def plaintext_credentials(self) -> bool:
        return sends_plaintext_credentials(
            self.scheme, has_credentials=self.username is not None or self.password is not None
        )

    @property
    def proxy_url(self) -> str:
        return self._proxy_url(include_credentials=True)

    @property
    def proxy_url_without_credentials(self) -> str:
        return self._proxy_url(include_credentials=False)

    def _proxy_url(self, *, include_credentials: bool) -> str:
        auth = ""
        if include_credentials and self.username:
            auth = f"{quote(self.username, safe='')}:{quote(self.password or '', safe='')}@"
        scheme = "socks5h" if self.scheme == "socks5" else self.scheme
        host = f"[{self.host}]" if ":" in self.host and not self.host.startswith("[") else self.host
        return f"{scheme}://{auth}{host}:{self.port}"

    def aiohttp_proxy_kwargs(self) -> dict[str, Any]:
        """Return ``proxy``/``proxy_headers`` kwargs for aiohttp request and ws_connect.

        Credentials travel in a ``Proxy-Authorization`` header instead of URL
        userinfo so aiohttp's ``ConnectionKey``/``Connection`` reprs and
        ``ClientHttpProxyError.__str__`` never carry the password. Credentials
        outside Latin-1 use UTF-8. aiohttp forwards ``proxy_headers``
        only on the CONNECT tunnel request, i.e. for TLS (``https``/``wss``)
        targets; callers must not use these kwargs for plaintext targets.
        """
        kwargs: dict[str, Any] = {"proxy": self.proxy_url_without_credentials}
        if self.username:
            kwargs["proxy_headers"] = {
                "Proxy-Authorization": _encode_basic_proxy_auth(self.username, self.password or ""),
            }
        return kwargs


@dataclass(frozen=True, slots=True)
class ResolvedUpstreamRoute:
    mode: str
    pool_id: str
    endpoint: ResolvedProxyEndpoint
    fallbacks: tuple[ResolvedProxyEndpoint, ...] = ()

    @property
    def endpoint_id(self) -> str:
        return self.endpoint.id

    @property
    def proxy_url(self) -> str:
        return self.endpoint.proxy_url

    def with_endpoint(
        self,
        endpoint: ResolvedProxyEndpoint,
        fallbacks: tuple[ResolvedProxyEndpoint, ...],
    ) -> "ResolvedUpstreamRoute":
        return ResolvedUpstreamRoute(self.mode, self.pool_id, endpoint, fallbacks)
