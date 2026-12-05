"""Process cache over ``dashboard_users`` for the request-path session check.

Mirrors :class:`app.core.config.settings_cache.SettingsCache`: a 5 s TTL bounds
staleness inside one replica, and every user write bumps the
``dashboard_users`` invalidation namespace so peer replicas drop their copy
before their next poll. Entries are keyed per user id / username and the
derived :class:`LocalAuthState` is cached as one value; ``invalidate`` drops
everything at once because any user write can change the derived state.
"""

from __future__ import annotations

import time

import anyio

from app.core.cache.bounded import ExpiringEntries
from app.core.cache.invalidation import NAMESPACE_DASHBOARD_USERS, get_cache_invalidation_poller
from app.db.models import DashboardUser
from app.db.session import SessionLocal
from app.modules.dashboard_users.repository import (
    DashboardUsersRepository,
    LocalAuthState,
    is_valid_username,
    normalize_username,
)

__all__ = [
    "DashboardUsersCache",
    "LocalAuthState",
    "get_dashboard_users_cache",
    "is_valid_username",
    "normalize_username",
]


class DashboardUsersCache:
    def __init__(self, *, ttl_seconds: float = 5.0, max_entries: int = 4096) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        self._ttl_seconds = ttl_seconds
        self._users_by_id: ExpiringEntries[str, DashboardUser | None] = ExpiringEntries(max_entries)
        self._users_by_username: ExpiringEntries[str, DashboardUser | None] = ExpiringEntries(max_entries)
        self._state: tuple[LocalAuthState, float] | None = None
        self._state_lock = anyio.Lock()
        self._user_locks = tuple(anyio.Lock() for _ in range(32))
        self._generation = 0

    def _fresh(self, cached_at: float, now: float) -> bool:
        return now - cached_at < self._ttl_seconds

    async def get_user(self, user_id: str) -> DashboardUser | None:
        return await self._lookup_user(user_id, by_username=False)

    async def get_user_by_username(self, normalized_username: str) -> DashboardUser | None:
        return await self._lookup_user(normalized_username, by_username=True)

    async def _lookup_user(self, key: str, *, by_username: bool) -> DashboardUser | None:
        entries = self._users_by_username if by_username else self._users_by_id
        entry = entries.lookup(key)
        if entry is not None:
            return entry[0]
        async with self._user_locks[hash((by_username, key)) % len(self._user_locks)]:
            entry = entries.lookup(key)
            if entry is not None:
                return entry[0]
            generation = self._generation
            async with SessionLocal() as session:
                repo = DashboardUsersRepository(session)
                user = await (repo.get_by_username(key) if by_username else repo.get_by_id(key))
            if generation == self._generation:
                entries.store(key, user, self._ttl_seconds)
            return user

    async def local_auth_state(self) -> LocalAuthState:
        now = time.monotonic()
        if self._state is not None and self._fresh(self._state[1], now):
            return self._state[0]
        async with self._state_lock:
            now = time.monotonic()
            if self._state is not None and self._fresh(self._state[1], now):
                return self._state[0]
            generation = self._generation
            async with SessionLocal() as session:
                state = await DashboardUsersRepository(session).local_auth_state()
            if generation == self._generation:
                self._state = (state, now)
            return state

    def clear(self) -> None:
        """Drop every cached entry without touching the invalidation bus (tests, pollers)."""

        self._generation += 1
        self._users_by_id.clear()
        self._users_by_username.clear()
        self._state = None

    async def invalidate(self, *, propagate: bool = True) -> None:
        """Drop the cache and, unless ``propagate`` is False, durably bump the
        cross-replica ``dashboard_users`` namespace before returning.

        User writes are security-bearing (credentials, status, session
        generation), so the bump is awaited rather than coalesced. The poller
        callback registers ``propagate=False`` so a remote bump never re-bumps.
        """

        self.clear()
        if propagate:
            poller = get_cache_invalidation_poller()
            if poller is not None:
                await poller.bump(NAMESPACE_DASHBOARD_USERS)


_dashboard_users_cache = DashboardUsersCache()


def get_dashboard_users_cache() -> DashboardUsersCache:
    return _dashboard_users_cache
