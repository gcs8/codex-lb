from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import partial
from typing import Protocol

from app.core.clock import REAL_SCHEDULER, Scheduler
from app.core.utils.shared_future import _await_cleanup_deferring_cancellation
from app.db.models import Account

_current: ContextVar[DeferredAccountHealth | None] = ContextVar("proxy_deferred_account_health", default=None)
logger = logging.getLogger(__name__)


@dataclass
class DeferredAccountHealth:
    scheduler: Scheduler = REAL_SCHEDULER
    writes: list[Callable[[], Awaitable[object]]] = field(default_factory=list)

    async def flush(self) -> None:
        async def drain() -> None:
            while self.writes:
                apply = self.writes.pop(0)
                try:
                    with bind_account_health(None):
                        await apply()
                except Exception:
                    logger.warning("Account health update failed after settlement", exc_info=True)

        if self.writes:
            cancellation = await _await_cleanup_deferring_cancellation(drain(), scheduler=self.scheduler)
            if cancellation is not None:
                raise cancellation

    async def stream(self, upstream: AsyncIterator[str]) -> AsyncIterator[str]:
        iterator = aiter(upstream)
        try:
            while True:
                with bind_account_health(self):
                    try:
                        chunk = await anext(iterator)
                    except StopAsyncIteration:
                        return
                yield chunk
        finally:
            with bind_account_health(self):
                close = getattr(iterator, "aclose", None)
                if close is not None:
                    cancellation = await _await_cleanup_deferring_cancellation(close(), scheduler=self.scheduler)
                    if cancellation is not None:
                        raise cancellation


@contextmanager
def bind_account_health(health: DeferredAccountHealth | None) -> Iterator[None]:
    token = _current.set(health)
    try:
        yield
    finally:
        _current.reset(token)


def current_account_health() -> DeferredAccountHealth | None:
    return _current.get()


async def apply_account_health(
    write: Callable[[], Awaitable[object]], deferred: DeferredAccountHealth | None = None
) -> None:
    health = deferred or current_account_health()
    if health is None:
        await write()
    else:
        health.writes.append(write)


class _AccountHealthWriter(Protocol):
    async def mark_permanent_failure(self, account: Account, error_code: str) -> bool: ...


async def record_permanent_failure(
    writer: _AccountHealthWriter, account: Account, code: str, deferred: DeferredAccountHealth | None = None
) -> None:
    await apply_account_health(partial(writer.mark_permanent_failure, account, code), deferred)
