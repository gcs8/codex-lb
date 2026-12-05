from unittest.mock import AsyncMock

import pytest

from app.core.audit import service

pytestmark = pytest.mark.unit


@pytest.mark.asyncio
async def test_audit_sinks_receive_credential_identifiers_and_prefixes(monkeypatch):
    sink = AsyncMock()
    monkeypatch.setattr(service, "get_audit_sinks", lambda: (sink,))
    identifiers = {
        "scim_token_id": "scim-1",
        "token_prefix": "sample",
        "key_id": "key-1",
        "api_key_id": "api-1",
        "apiKeyId": "api-2",
    }
    credentials = ["apiKey", "privateKey", "clientSecret", "totpSecret", "bootstrapToken", "scimToken"]
    await service.AuditService.log(
        "credential_updated", details={**identifiers, **dict.fromkeys(credentials, "hidden")}
    )

    sink.emit.assert_awaited_once()
    assert sink.emit.await_args.args[0].details == identifiers
