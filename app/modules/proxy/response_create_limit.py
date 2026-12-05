from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from app.core.clients.proxy import ProxyResponseError
from app.core.errors import OpenAIErrorEnvelope


class ResponseCreateTooLarge(ProxyResponseError):
    def __init__(self, size: int, payload: OpenAIErrorEnvelope, write_dump: Callable[[], bool]) -> None:
        super().__init__(
            400,
            payload,
            failure_phase="validation",
            failure_detail=f"response.create_bytes={size}",
        )
        self.write_dump = write_dump


@asynccontextmanager
async def write_guarded_response_dump() -> AsyncIterator[None]:
    """Finish diagnostics at the async boundary of synchronous request preparation."""
    try:
        yield
    except ResponseCreateTooLarge as exc:
        try:
            await asyncio.to_thread(exc.write_dump)
        except Exception:
            logging.getLogger(__name__).exception("Failed to write response size diagnostic")
        raise
