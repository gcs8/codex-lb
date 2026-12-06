from __future__ import annotations

import os
import time
from datetime import datetime, timedelta

import pytest

from app.core.clients.rate_limit_reset_credits import RateLimitResetCreditsSnapshot
from app.core.crypto import TokenEncryptor
from app.core.usage import capacity_for_plan
from app.core.utils.time import naive_utc_to_epoch, utcnow
from app.db.models import Account, AccountStatus, ApiKey, RequestLog
from app.db.session import SessionLocal
from app.modules.accounts.repository import AccountsRepository
from app.modules.accounts.schemas import AccountSummary
from app.modules.dashboard.weekly_pace import _weekly_timing
from app.modules.rate_limit_reset_credits.store import get_rate_limit_reset_credits_store
from app.modules.request_logs.repository import RequestLogsRepository
from app.modules.usage.repository import AdditionalUsageRepository, UsageRepository


def _weekly(plan: str, fraction: float = 1.0) -> float:
    """Plan weekly capacity x fraction. Credit figures in these tests were authored
    against the old monthly-as-weekly constants; they scale with the plan's weekly
    capacity (gcs8/codex-lb#7), while percentages are unchanged."""
    capacity = capacity_for_plan(plan, "secondary")
    assert capacity is not None
    return capacity * fraction


pytestmark = pytest.mark.integration


def _make_account(
    account_id: str,
    email: str,
    plan_type: str = "plus",
    status: AccountStatus = AccountStatus.ACTIVE,
) -> Account:
    encryptor = TokenEncryptor()
    return Account(
        id=account_id,
        email=email,
        plan_type=plan_type,
        access_token_encrypted=encryptor.encrypt("access"),
        refresh_token_encrypted=encryptor.encrypt("refresh"),
        id_token_encrypted=encryptor.encrypt("id"),
        last_refresh=utcnow(),
        status=status,
        deactivation_reason=None,
    )


def test_weekly_credit_pace_timing_treats_naive_reset_as_utc():
    if not hasattr(time, "tzset"):
        pytest.skip("tzset is required to simulate non-UTC local time")

    original_tz = os.environ.get("TZ")
    os.environ["TZ"] = "Asia/Seoul"
    time.tzset()
    try:
        fixed_now = datetime(2026, 5, 18, 12, 0, 0)
        reset_at = fixed_now + timedelta(days=4)
        now_ms = naive_utc_to_epoch(fixed_now) * 1000.0
        timing = _weekly_timing(
            AccountSummary(
                account_id="acc_tz",
                email="tz@example.com",
                display_name="tz@example.com",
                plan_type="pro",
                status="active",
                reset_at_secondary=reset_at,
                window_minutes_secondary=10080,
                capacity_credits_secondary=50_400.0,
                remaining_credits_secondary=40_320.0,
            ),
            now_ms,
        )
    finally:
        if original_tz is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = original_tz
        time.tzset()

    assert timing is not None
    assert timing[2] == pytest.approx(naive_utc_to_epoch(reset_at) * 1000.0)


@pytest.mark.asyncio
async def test_usage_sync_matches_overview_across_usage_windows(async_client):
    async def assert_sync(expected):
        overview = await async_client.get("/api/dashboard/overview")
        sync = await async_client.get("/api/dashboard/usage-sync")
        assert sync.status_code == overview.status_code == 200
        assert sync.json() == {"lastSyncAt": overview.json()["lastSyncAt"]}
        assert sync.json()["lastSyncAt"] == expected

    await assert_sync(None)
    now = utcnow().replace(microsecond=0)
    async with SessionLocal() as session:
        await AccountsRepository(session).upsert(_make_account("sync", "sync@example.test"))
        usage = UsageRepository(session)
        await usage.add_entry("sync", 5.0, window="unknown", recorded_at=now + timedelta(days=1))
        for seconds, window in enumerate((None, "primary", "secondary", "monthly")):
            at = now + timedelta(seconds=seconds)
            await usage.add_entry("sync", 5.0, window=window, recorded_at=at)
            await assert_sync(at.isoformat() + "Z")
        at = now + timedelta(minutes=1)
        await AdditionalUsageRepository(session).add_entry(
            "sync", "extra", "extra", "primary", 10.0, recorded_at=at, quota_key="extra"
        )
        await assert_sync(at.isoformat() + "Z")


@pytest.mark.asyncio
async def test_dashboard_overview_combines_data(async_client, db_setup):
    now = utcnow().replace(microsecond=0)
    primary_time = now - timedelta(minutes=5)
    secondary_time = now - timedelta(minutes=2)

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)
        logs_repo = RequestLogsRepository(session)

        await accounts_repo.upsert(_make_account("acc_dash", "dash@example.com"))
        await usage_repo.add_entry(
            "acc_dash",
            20.0,
            window="primary",
            recorded_at=primary_time,
        )
        await usage_repo.add_entry(
            "acc_dash",
            40.0,
            window="secondary",
            recorded_at=secondary_time,
        )
        await logs_repo.add_log(
            account_id="acc_dash",
            request_id="req_dash_1",
            model="gpt-5.1",
            input_tokens=100,
            output_tokens=50,
            latency_ms=50,
            status="success",
            error_code=None,
            conversation_id="conv-dash",
            requested_at=now - timedelta(minutes=1),
        )

    response = await async_client.get("/api/dashboard/overview")
    assert response.status_code == 200
    payload = response.json()

    assert payload["summary"]["monthlyWindow"] is None
    assert payload["accounts"][0]["accountId"] == "acc_dash"
    assert payload["accounts"][0]["capacityCreditsSecondary"] == pytest.approx(_weekly("plus"))
    assert payload["accounts"][0]["remainingCreditsSecondary"] == pytest.approx(_weekly("plus", 4536.0 / 7560.0))
    assert payload["timeframe"] == {
        "key": "7d",
        "windowMinutes": 10080,
        "bucketSeconds": 21600,
        "bucketCount": 28,
    }
    assert payload["summary"]["primaryWindow"]["capacityCredits"] == pytest.approx(225.0)
    assert payload["summary"]["cost"]["totalUsd"] == pytest.approx(0.000625)
    assert payload["summary"]["metrics"]["requests"] == 1
    assert payload["summary"]["metrics"]["tokens"] == 150
    assert payload["summary"]["metrics"]["cachedInputTokens"] == 0
    assert payload["summary"]["metrics"]["errorRate"] == pytest.approx(0.0)
    assert payload["summary"]["metrics"]["errorCount"] == 0
    assert payload["windows"]["primary"]["windowKey"] == "primary"
    assert payload["windows"]["secondary"]["windowKey"] == "secondary"
    assert "requestLogs" not in payload
    assert payload["lastSyncAt"] == secondary_time.isoformat() + "Z"
    sync = await async_client.get("/api/dashboard/usage-sync")
    assert sync.status_code == 200
    assert sync.json() == {"lastSyncAt": payload["lastSyncAt"]}

    # Verify trends are present and have 28 data points each
    assert "trends" in payload
    trends = payload["trends"]
    assert len(trends["requests"]) == 28
    assert len(trends["tokens"]) == 28
    assert len(trends["cost"]) == 28
    assert len(trends["errorRate"]) == 28
    assert len(trends["conversations"]) == 28

    # At least one trend point should have non-zero request count
    request_values = [p["v"] for p in trends["requests"]]
    assert any(v > 0 for v in request_values)
    conversation_values = [p["v"] for p in trends["conversations"]]
    assert any(v > 0 for v in conversation_values)


@pytest.mark.asyncio
async def test_dashboard_reserves_preserve_subscription_forecast(async_client, monkeypatch):
    now = utcnow().replace(microsecond=0)
    monkeypatch.setattr("app.modules.dashboard.service.utcnow", lambda: now)
    reset = naive_utc_to_epoch(now + timedelta(hours=4))
    accounts = [
        ("Orion", AccountStatus.QUOTA_EXCEEDED, 2, 4, 60_000, False),
        ("Vega", AccountStatus.ACTIVE, 4, 2, 2500, False),
        ("Lyra", AccountStatus.ACTIVE, 0, 1, 1000, True),
        ("Corvus", AccountStatus.ACTIVE, 0, 1, None, False),
        ("Hydra", AccountStatus.PAUSED, 8, 1, 50_000, False),
        ("Draco", AccountStatus.DEACTIVATED, 8, 1, 50_000, False),
    ]
    async with SessionLocal() as session:
        usage = UsageRepository(session)
        latest = {}
        for name, status, *_ in accounts:
            account = _make_account(name, f"{name}@example.test", plan_type="pro", status=status)
            account.chatgpt_account_id = name
            account.reset_at = reset
            await AccountsRepository(session).upsert(account)
            for minutes_ago, used in [(120, 60), (0, 95)]:
                latest[name] = await usage.add_entry(
                    name,
                    used,
                    window="secondary",
                    window_minutes=10080,
                    reset_at=reset,
                    recorded_at=now - timedelta(minutes=minutes_ago),
                )

        before_response = await async_client.get("/api/dashboard/overview")
        before_response.raise_for_status()
        before = before_response.json()
        assert before["summary"]["creditReserves"]["purchasedAccountCount"] == 0
        assert before["weeklyCreditPace"]["depletionEtaHours"] > 0
        assert before["weeklyCreditPace"]["burnRateRecentCreditsPerHour"] > 0
        for name, _, count, days, balance, unlimited in accounts:
            latest[name].credits_has = True
            latest[name].credits_balance = balance
            latest[name].credits_unlimited = unlimited
            await get_rate_limit_reset_credits_store().set(
                name,
                RateLimitResetCreditsSnapshot(available_count=count, nearest_expires_at=now + timedelta(days=days)),
            )
        await session.commit()

    after_response = await async_client.get("/api/dashboard/overview")
    after_response.raise_for_status()
    after = after_response.json()
    assert after["summary"]["creditReserves"] == {
        "availableResetCredits": 6,
        "nearestResetCreditExpiresAt": (now + timedelta(days=2)).isoformat() + "Z",
        "purchasedCredits": 62_500,
        "purchasedAccountCount": 4,
        "hasUnlimitedPurchasedCredits": True,
    }
    assert before["summary"]["secondaryWindow"] == after["summary"]["secondaryWindow"]
    assert before["weeklyCreditPace"] == after["weeklyCreditPace"]
    orion = next(account for account in after["accounts"] if account["accountId"] == "Orion")
    assert orion["status"] == "active"
    assert orion["subscriptionQuotaExceeded"] is True


@pytest.mark.asyncio
async def test_dashboard_overview_carries_weekly_runway_fields_and_attribution(
    app_instance,
    async_client,
    db_setup,
    monkeypatch: pytest.MonkeyPatch,
):
    fixed_now = datetime(2026, 8, 17, 12, 0, 0)
    monkeypatch.setattr("app.modules.dashboard.service.utcnow", lambda: fixed_now)
    reset_at = int(naive_utc_to_epoch(fixed_now + timedelta(hours=4)))

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)
        await accounts_repo.upsert(_make_account("acc-runway", "runway@example.com", plan_type="pro"))
        for minutes_ago, used_percent in (
            (170, 70.0),
            (130, 80.0),
            (110, 80.0),
            (70, 90.0),
            (50, 90.0),
            (1, 95.0),
        ):
            await usage_repo.add_entry(
                "acc-runway",
                used_percent,
                window="secondary",
                window_minutes=10_080,
                reset_at=reset_at,
                recorded_at=fixed_now - timedelta(minutes=minutes_ago),
            )
        session.add(ApiKey(id="key-runway", name="Runway key", key_hash="hash-runway", key_prefix="run"))
        session.add(
            RequestLog(
                account_id="acc-runway",
                api_key_id="key-runway",
                request_id="runway-request",
                requested_at=fixed_now - timedelta(minutes=10),
                model="gpt-5.1",
                status="success",
                input_tokens=100,
                output_tokens=25,
                reasoning_tokens=10,
                cached_input_tokens=20,
            )
        )
        await session.commit()

    response = await async_client.get("/api/dashboard/overview")

    assert response.status_code == 200
    pace = response.json()["weeklyCreditPace"]
    assert pace is not None
    assert pace["headroomPercent"] == pytest.approx(5.0)
    assert pace["headroomCredits"] == pytest.approx(_weekly("pro", 0.05))
    assert pace["burnRateRecentCreditsPerHour"] == pytest.approx(_weekly("pro", 4_473.3727810651 / 50_400.0))
    assert pace["depletionEtaHours"] == pytest.approx(0.5633333333)
    assert pace["nextReliefInHours"] == pytest.approx(4.0)
    assert pace["nextReliefCredits"] == pytest.approx(_weekly("pro", 0.95))
    assert pace["runwayStatus"] == "runs_dry"
    assert pace["status"] == "danger"
    assert pace["saturatedAccountCount"] == 0
    assert pace["addProAccounts"] is None
    assert len(pace["resetEvents"]) == 1
    assert pace["topApiKeys"] == [
        {
            "apiKeyId": "key-runway",
            "name": "Runway key",
            "requests": 1,
            "billableTokens": 125,
            "cachedTokens": 20,
            "dominantModel": "gpt-5.1",
        }
    ]
    assert pace["scheduledUsedPercent"] == pytest.approx(97.619, abs=0.01)

    from app.core.auth.dashboard_access import guest_principal
    from app.core.auth.dependencies import validate_dashboard_session

    monkeypatch.setitem(app_instance.dependency_overrides, validate_dashboard_session, guest_principal)
    for path in ("/api/dashboard/overview", "/api/dashboard/projections"):
        restricted = await async_client.get(path)
        assert restricted.status_code == 200
        assert restricted.json()["weeklyCreditPace"]["topApiKeys"] == []


@pytest.mark.asyncio
async def test_dashboard_overview_omits_weekly_pace_value_without_weekly_data(
    async_client,
    db_setup,
):
    async with SessionLocal() as session:
        await AccountsRepository(session).upsert(_make_account("acc-no-weekly", "no-weekly@example.com"))

    response = await async_client.get("/api/dashboard/overview")

    assert response.status_code == 200
    assert response.json()["weeklyCreditPace"] is None


@pytest.mark.asyncio
async def test_dashboard_overview_counts_distinct_nonblank_conversations_in_timeframe(
    async_client,
    db_setup,
    monkeypatch: pytest.MonkeyPatch,
):
    now = datetime(2026, 4, 3, 10, 37, 0)
    monkeypatch.setattr("app.modules.dashboard.service.utcnow", lambda: now)

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        await accounts_repo.upsert(_make_account("acc_dash_conversations", "dash-conversations@example.com"))
        session.add_all(
            [
                RequestLog(
                    account_id="acc_dash_conversations",
                    request_id="dash-conversation-1",
                    requested_at=now - timedelta(minutes=5),
                    model="gpt-5.1",
                    status="success",
                    conversation_id="conv-a",
                ),
                RequestLog(
                    account_id="acc_dash_conversations",
                    request_id="dash-conversation-2",
                    requested_at=now - timedelta(minutes=4),
                    model="gpt-5.1",
                    status="success",
                    conversation_id="conv-a",
                ),
                RequestLog(
                    account_id="acc_dash_conversations",
                    request_id="dash-conversation-3",
                    requested_at=now - timedelta(minutes=3),
                    model="gpt-5.1",
                    status="success",
                    conversation_id="conv-b",
                ),
                RequestLog(
                    account_id="acc_dash_conversations",
                    request_id="dash-conversation-repeat-other-bucket",
                    requested_at=now - timedelta(hours=1, minutes=5),
                    model="gpt-5.1",
                    status="success",
                    conversation_id="conv-a",
                ),
                RequestLog(
                    account_id="acc_dash_conversations",
                    request_id="dash-conversation-null",
                    requested_at=now - timedelta(minutes=2),
                    model="gpt-5.1",
                    status="success",
                    conversation_id=None,
                ),
                RequestLog(
                    account_id="acc_dash_conversations",
                    request_id="dash-conversation-empty",
                    requested_at=now - timedelta(minutes=1),
                    model="gpt-5.1",
                    status="success",
                    conversation_id="",
                ),
                RequestLog(
                    account_id="acc_dash_conversations",
                    request_id="dash-conversation-whitespace",
                    requested_at=now,
                    model="gpt-5.1",
                    status="success",
                    conversation_id="   ",
                ),
                RequestLog(
                    account_id="acc_dash_conversations",
                    request_id="dash-conversation-tab",
                    requested_at=now,
                    model="gpt-5.1",
                    status="success",
                    conversation_id="\t",
                ),
                RequestLog(
                    account_id="acc_dash_conversations",
                    request_id="dash-conversation-newline",
                    requested_at=now,
                    model="gpt-5.1",
                    status="success",
                    conversation_id="\n",
                ),
                RequestLog(
                    account_id="acc_dash_conversations",
                    request_id="dash-conversation-warmup",
                    requested_at=now - timedelta(minutes=1),
                    model="gpt-5.1",
                    status="success",
                    request_kind="warmup",
                    conversation_id="conv-warmup",
                ),
                RequestLog(
                    account_id="acc_dash_conversations",
                    request_id="dash-conversation-old",
                    requested_at=now - timedelta(days=2),
                    model="gpt-5.1",
                    status="success",
                    conversation_id="conv-old",
                ),
            ]
        )
        await session.commit()

    response = await async_client.get("/api/dashboard/overview?timeframe=1d")

    assert response.status_code == 200
    payload = response.json()
    assert payload["summary"]["metrics"]["conversations"] == 2
    assert payload["summary"]["metrics"]["conversationRequests"] == 4

    populated_conversation_values = [point["v"] for point in payload["trends"]["conversations"] if point["v"] > 0]
    assert populated_conversation_values == [1.0, 2.0]
    assert max(populated_conversation_values) == 2.0
    assert sum(point["v"] for point in payload["trends"]["conversations"]) == 3.0


@pytest.mark.asyncio
async def test_dashboard_overview_counts_distinct_sessions_alongside_conversations(
    async_client,
    db_setup,
    monkeypatch: pytest.MonkeyPatch,
):
    """Codex / Hermes traffic carries session_id, not conversation_id; the
    overview reports both (gcs8/codex-lb#9). Warmups, blanks and rows outside
    the timeframe don't count."""
    now = datetime(2026, 4, 3, 10, 37, 0)
    monkeypatch.setattr("app.modules.dashboard.service.utcnow", lambda: now)

    async with SessionLocal() as session:
        await AccountsRepository(session).upsert(_make_account("acc_dash_sessions", "dash-sessions@example.com"))

        def _log(request_id: str, minutes_ago: float, **extra) -> RequestLog:
            return RequestLog(
                account_id="acc_dash_sessions",
                request_id=request_id,
                requested_at=now - timedelta(minutes=minutes_ago),
                model="gpt-5.1",
                status="success",
                **extra,
            )

        session.add_all(
            [
                _log("s1-a", 5, session_id="sess-1"),
                _log("s1-b", 4, session_id="sess-1"),
                _log("s2-a", 3, session_id="sess-2"),
                _log("conv-only", 2, conversation_id="conv-x"),
                _log("blank", 2, session_id=""),
                _log("warmup", 1, session_id="sess-warm", request_kind="warmup"),
                _log("old", 60 * 48, session_id="sess-old"),
            ]
        )
        await session.commit()

    response = await async_client.get("/api/dashboard/overview?timeframe=1d")

    assert response.status_code == 200
    metrics = response.json()["summary"]["metrics"]
    assert metrics["sessions"] == 2
    assert metrics["sessionRequests"] == 3
    assert metrics["conversations"] == 1


@pytest.mark.asyncio
async def test_conversation_list_agrees_with_dashboard_activity_window(
    async_client,
    db_setup,
    monkeypatch: pytest.MonkeyPatch,
):
    now = utcnow().replace(microsecond=0)
    monkeypatch.setattr("app.modules.dashboard.service.utcnow", lambda: now)
    since = now - timedelta(days=1)

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        await accounts_repo.upsert(_make_account("acc_conversation_window", "conversation-window@example.com"))
        session.add_all(
            [
                RequestLog(
                    account_id="acc_conversation_window",
                    request_id="conversation-window-old",
                    requested_at=now - timedelta(days=2),
                    model="gpt-5.1",
                    status="success",
                    conversation_id="conv-a",
                ),
                RequestLog(
                    account_id="acc_conversation_window",
                    request_id="conversation-window-active",
                    requested_at=now - timedelta(hours=1),
                    model="gpt-5.1",
                    status="success",
                    conversation_id="conv-a",
                ),
                RequestLog(
                    account_id="acc_conversation_window",
                    request_id="conversation-window-outside",
                    requested_at=now - timedelta(days=2),
                    model="gpt-5.1",
                    status="success",
                    conversation_id="conv-b",
                ),
                RequestLog(
                    account_id="acc_conversation_window",
                    request_id="conversation-window-deleted",
                    requested_at=now - timedelta(hours=2),
                    model="gpt-5.1",
                    status="success",
                    conversation_id="conv-deleted",
                    deleted_at=now - timedelta(hours=1),
                ),
            ]
        )
        await session.commit()

    conversations_response = await async_client.get("/api/conversations", params={"since": since.isoformat()})
    dashboard_response = await async_client.get("/api/dashboard/overview?timeframe=1d")

    assert conversations_response.status_code == 200
    assert dashboard_response.status_code == 200
    conversations = conversations_response.json()
    dashboard = dashboard_response.json()
    assert [row["conversationId"] for row in conversations["conversations"]] == ["conv-a"]
    assert conversations["total"] == 1
    assert dashboard["summary"]["metrics"]["conversations"] == 1
    assert dashboard["summary"]["metrics"]["conversationRequests"] == 1
    assert sum(point["v"] for point in dashboard["trends"]["conversations"]) == 1.0


@pytest.mark.asyncio
async def test_dashboard_overview_metrics_keep_soft_deleted_request_logs(async_client, db_setup):
    now = utcnow().replace(microsecond=0)

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        logs_repo = RequestLogsRepository(session)
        await accounts_repo.upsert(_make_account("acc_dash_deleted", "dash-deleted@example.com"))
        await logs_repo.add_log(
            account_id="acc_dash_deleted",
            request_id="req_dash_deleted_1",
            model="gpt-5.1",
            input_tokens=40,
            output_tokens=10,
            latency_ms=40,
            status="success",
            error_code=None,
            requested_at=now - timedelta(minutes=2),
        )

    delete_response = await async_client.delete("/api/accounts/acc_dash_deleted")
    assert delete_response.status_code == 200

    overview = await async_client.get("/api/dashboard/overview")
    assert overview.status_code == 200
    payload = overview.json()

    assert payload["accounts"] == []
    assert payload["summary"]["metrics"]["requests"] == 1
    assert payload["summary"]["metrics"]["tokens"] == 50
    request_values = [point["v"] for point in payload["trends"]["requests"]]
    assert any(value > 0 for value in request_values)


@pytest.mark.asyncio
async def test_dashboard_overview_maps_weekly_only_primary_to_secondary(async_client, db_setup):
    now = utcnow().replace(microsecond=0)

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)

        await accounts_repo.upsert(_make_account("acc_plus", "plus@example.com", plan_type="plus"))
        await accounts_repo.upsert(_make_account("acc_free", "free@example.com", plan_type="free"))

        await usage_repo.add_entry(
            "acc_plus",
            20.0,
            window="primary",
            window_minutes=300,
            recorded_at=now - timedelta(minutes=2),
        )
        await usage_repo.add_entry(
            "acc_free",
            20.0,
            window="primary",
            window_minutes=10080,
            recorded_at=now - timedelta(minutes=1),
        )
        await usage_repo.add_entry(
            "acc_plus",
            40.0,
            window="secondary",
            window_minutes=10080,
            recorded_at=now - timedelta(minutes=1),
        )

    response = await async_client.get("/api/dashboard/overview")
    assert response.status_code == 200
    payload = response.json()

    accounts = {item["accountId"]: item for item in payload["accounts"]}

    assert payload["summary"]["primaryWindow"]["windowMinutes"] == 300
    assert payload["windows"]["primary"]["windowMinutes"] == 300
    assert payload["summary"]["secondaryWindow"]["windowMinutes"] == 10080
    assert accounts["acc_free"]["windowMinutesPrimary"] is None
    assert accounts["acc_free"]["windowMinutesSecondary"] == 10080
    assert accounts["acc_free"]["usage"]["secondaryRemainingPercent"] == pytest.approx(80.0)


@pytest.mark.asyncio
async def test_dashboard_overview_weekly_primary_beats_no_data_secondary_placeholder(async_client, db_setup):
    # Regression: upstream reports the weekly window in the primary slot and an
    # empty no-data secondary placeholder (used_percent=0, no window duration, no
    # reset). Both rows are written milliseconds apart in the same fetch. Before
    # the data-aware tiebreak, the sub-second younger placeholder won and the
    # dashboard weekly remaining jumped to 100%. The real weekly used_percent
    # must drive the secondary remaining percent instead.
    now = utcnow().replace(microsecond=0)
    reset_at = int(naive_utc_to_epoch(now + timedelta(days=2)))

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)

        await accounts_repo.upsert(_make_account("acc_weekly_placeholder", "weekly-placeholder@example.com"))

        # Real weekly window reported in the primary slot.
        await usage_repo.add_entry(
            "acc_weekly_placeholder",
            74.0,
            window="primary",
            window_minutes=10080,
            reset_at=reset_at,
            recorded_at=now - timedelta(milliseconds=13),
        )
        # Empty secondary placeholder written ~13ms later in the same fetch.
        await usage_repo.add_entry(
            "acc_weekly_placeholder",
            0.0,
            window="secondary",
            window_minutes=0,
            reset_at=None,
            recorded_at=now,
        )

    response = await async_client.get("/api/dashboard/overview")
    assert response.status_code == 200
    payload = response.json()

    account = payload["accounts"][0]
    # The weekly primary row (74% used) must be remapped onto the secondary
    # slot, not the no-data placeholder (0% used -> 100% remaining).
    assert account["windowMinutesPrimary"] is None
    assert account["windowMinutesSecondary"] == 10080
    assert account["usage"]["secondaryRemainingPercent"] == pytest.approx(26.0)
    assert account["remainingCreditsSecondary"] == pytest.approx(_weekly("plus", 0.26))


@pytest.mark.asyncio
async def test_dashboard_overview_exposes_monthly_only_free_account(async_client, db_setup):
    now = utcnow().replace(microsecond=0)

    reset = now + timedelta(days=12)
    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)

        await accounts_repo.upsert(_make_account("acc_free_monthly", "free-monthly@example.com", plan_type="free"))
        await usage_repo.add_entry(
            "acc_free_monthly", 10.0, window="secondary", window_minutes=10080, recorded_at=now - timedelta(days=1)
        )
        await usage_repo.add_entry(
            "acc_free_monthly",
            20.0,
            window="monthly",
            window_minutes=43200,
            reset_at=naive_utc_to_epoch(reset),
            recorded_at=now - timedelta(minutes=1),
        )

    response = await async_client.get("/api/dashboard/overview")
    assert response.status_code == 200
    payload = response.json()

    accounts = {item["accountId"]: item for item in payload["accounts"]}
    account = accounts["acc_free_monthly"]
    assert payload["lastSyncAt"] == (now - timedelta(minutes=1)).isoformat() + "Z"
    assert account["usage"]["monthlyRemainingPercent"] == pytest.approx(80.0)
    assert account["windowMinutesPrimary"] is None
    assert account["windowMinutesSecondary"] is None
    assert account["windowMinutesMonthly"] == 43200
    assert payload["summary"]["secondaryWindow"]["capacityCredits"] == 0

    assert payload["summary"]["monthlyWindow"] == {
        "accountCount": 1,
        "windowMinutes": 43200,
        "remainingPercent": pytest.approx(80),
        "remainingCredits": pytest.approx(907.2),
        "capacityCredits": 1134,
        "resetAt": reset.isoformat() + "Z",
    }

    # A plan with an observed percentage but no known allowance cannot be pooled in credits.
    async with SessionLocal() as session:
        await AccountsRepository(session).upsert(_make_account("team", "team@example.com", plan_type="team"))
        await UsageRepository(session).add_entry(
            "team", 96, window="monthly", window_minutes=43200, reset_at=naive_utc_to_epoch(now + timedelta(days=1))
        )

    response = await async_client.get("/api/dashboard/overview")
    assert response.status_code == 200
    assert response.json()["summary"]["monthlyWindow"] == {
        "accountCount": 2,
        "windowMinutes": 43200,
        "remainingPercent": 42,
        "remainingCredits": None,
        "capacityCredits": None,
        "resetAt": (now + timedelta(days=1)).isoformat() + "Z",
    }


@pytest.mark.asyncio
async def test_dashboard_overview_derives_quota_status_from_current_weekly_usage(async_client, db_setup):
    now = utcnow().replace(microsecond=0)

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)

        await accounts_repo.upsert(_make_account("acc_weekly_full", "weekly-full@example.com"))
        await usage_repo.add_entry(
            "acc_weekly_full",
            5.0,
            window="primary",
            window_minutes=300,
            recorded_at=now - timedelta(minutes=2),
        )
        await usage_repo.add_entry(
            "acc_weekly_full",
            100.0,
            window="secondary",
            window_minutes=10080,
            reset_at=int(naive_utc_to_epoch(now + timedelta(days=2))),
            recorded_at=now - timedelta(minutes=1),
        )

    response = await async_client.get("/api/dashboard/overview")
    assert response.status_code == 200
    payload = response.json()

    accounts = {item["accountId"]: item for item in payload["accounts"]}
    account = accounts["acc_weekly_full"]
    assert account["status"] == "quota_exceeded"
    assert account["usage"]["primaryRemainingPercent"] == pytest.approx(95.0)
    assert account["usage"]["secondaryRemainingPercent"] == pytest.approx(0.0)


@pytest.mark.asyncio
async def test_dashboard_overview_counts_weekly_only_promax_capacity(async_client, db_setup):
    now = utcnow().replace(microsecond=0)

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)

        await accounts_repo.upsert(_make_account("acc_promax", "promax@example.com", plan_type="promax"))
        await usage_repo.add_entry(
            "acc_promax",
            0.0,
            window="secondary",
            window_minutes=10080,
            recorded_at=now - timedelta(minutes=1),
        )

    response = await async_client.get("/api/dashboard/overview")
    assert response.status_code == 200
    payload = response.json()
    account = payload["accounts"][0]

    assert account["planType"] == "promax"
    assert account["capacityCreditsPrimary"] == 0.0
    assert account["remainingCreditsPrimary"] is None
    assert account["windowMinutesPrimary"] is None
    assert account["capacityCreditsSecondary"] == pytest.approx(_weekly("promax"))
    assert account["remainingCreditsSecondary"] == pytest.approx(_weekly("promax"))
    assert payload["summary"]["primaryWindow"]["capacityCredits"] == 0.0
    assert payload["summary"]["primaryWindow"]["remainingCredits"] == 0.0
    assert payload["summary"]["secondaryWindow"]["capacityCredits"] == pytest.approx(_weekly("promax"))
    assert payload["summary"]["secondaryWindow"]["remainingCredits"] == pytest.approx(_weekly("promax"))


@pytest.mark.asyncio
async def test_dashboard_projections_weekly_credit_pace_excludes_inactive_and_stale_accounts(
    async_client,
    db_setup,
    monkeypatch: pytest.MonkeyPatch,
):
    fixed_now = datetime(2026, 5, 18, 12, 0, 0)
    monkeypatch.setattr("app.modules.dashboard.service.utcnow", lambda: fixed_now)
    reset_at = int(naive_utc_to_epoch(fixed_now + timedelta(days=4)))

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)

        await accounts_repo.upsert(_make_account("acc_active_fresh", "fresh@example.com", plan_type="pro"))
        await accounts_repo.upsert(
            _make_account(
                "acc_quota_exceeded_fresh",
                "quota@example.com",
                plan_type="pro",
                status=AccountStatus.QUOTA_EXCEEDED,
            )
        )
        await accounts_repo.upsert(_make_account("acc_active_stale", "stale@example.com", plan_type="pro"))
        await accounts_repo.upsert(
            _make_account(
                "acc_inactive_fresh",
                "inactive@example.com",
                plan_type="pro",
                status=AccountStatus.DEACTIVATED,
            )
        )
        await accounts_repo.upsert(
            _make_account(
                "acc_reauth_fresh",
                "reauth@example.com",
                plan_type="pro",
                status=AccountStatus.REAUTH_REQUIRED,
            )
        )

        await usage_repo.add_entry(
            "acc_active_fresh",
            20.0,
            window="secondary",
            window_minutes=10080,
            reset_at=reset_at,
            recorded_at=fixed_now - timedelta(minutes=1),
        )
        await usage_repo.add_entry(
            "acc_quota_exceeded_fresh",
            100.0,
            window="secondary",
            window_minutes=10080,
            reset_at=reset_at,
            recorded_at=fixed_now - timedelta(minutes=1),
        )
        await usage_repo.add_entry(
            "acc_active_stale",
            80.0,
            window="secondary",
            window_minutes=10080,
            reset_at=reset_at,
            recorded_at=fixed_now - timedelta(minutes=10),
        )
        await usage_repo.add_entry(
            "acc_inactive_fresh",
            90.0,
            window="secondary",
            window_minutes=10080,
            reset_at=reset_at,
            recorded_at=fixed_now - timedelta(minutes=1),
        )
        await usage_repo.add_entry(
            "acc_reauth_fresh",
            100.0,
            window="secondary",
            window_minutes=10080,
            reset_at=reset_at,
            recorded_at=fixed_now - timedelta(minutes=1),
        )

    response = await async_client.get("/api/dashboard/projections")
    assert response.status_code == 200
    payload = response.json()

    pace = payload["weeklyCreditPace"]
    assert pace["accountCount"] == 3
    assert pace["staleAccountCount"] == 1
    assert pace["inactiveAccountCount"] == 1
    assert pace["totalFullCredits"] == pytest.approx(_weekly("pro", 3))
    assert pace["actualUsedPercent"] == pytest.approx(73.333, abs=0.01)
    assert pace["scheduledUsedPercent"] == pytest.approx(42.857, abs=0.01)
    assert pace["scheduleGapCredits"] == pytest.approx(_weekly("pro", 46_080.0 / 50_400.0), abs=1.0)
    # Individual accounts already exceed their elapsed share of the week.
    assert pace["runwayStatus"] == "tight"
    assert pace["status"] == "ahead"


@pytest.mark.asyncio
async def test_dashboard_projections_weekly_credit_pace_forecast_uses_recent_slope_not_full_window_average(
    async_client,
    db_setup,
    monkeypatch: pytest.MonkeyPatch,
):
    fixed_now = datetime(2026, 5, 18, 12, 0, 0)
    monkeypatch.setattr("app.modules.dashboard.service.utcnow", lambda: fixed_now)
    reset_at = int(naive_utc_to_epoch(fixed_now + timedelta(days=5, hours=18)))

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)

        await accounts_repo.upsert(_make_account("acc_recent_flat", "flat@example.com", plan_type="pro"))
        await usage_repo.add_entry(
            "acc_recent_flat",
            0.0,
            window="secondary",
            window_minutes=10080,
            reset_at=reset_at,
            recorded_at=fixed_now - timedelta(days=1),
        )
        await usage_repo.add_entry(
            "acc_recent_flat",
            24.0,
            window="secondary",
            window_minutes=10080,
            reset_at=reset_at,
            recorded_at=fixed_now - timedelta(hours=3),
        )
        await usage_repo.add_entry(
            "acc_recent_flat",
            24.0,
            window="secondary",
            window_minutes=10080,
            reset_at=reset_at,
            recorded_at=fixed_now - timedelta(minutes=1),
        )

    response = await async_client.get("/api/dashboard/projections")
    assert response.status_code == 200
    payload = response.json()

    pace = payload["weeklyCreditPace"]
    assert pace["accountCount"] == 1
    assert pace["actualUsedPercent"] == pytest.approx(24.0)
    assert pace["scheduledUsedPercent"] == pytest.approx(17.857, abs=0.01)
    assert pace["scheduleGapCredits"] == pytest.approx(_weekly("pro", 3_096.0 / 50_400.0), abs=1.0)
    assert pace["projectedShortfallCredits"] == 0
    assert pace["forecastBurnRateCreditsPerHour"] == pytest.approx(0.0)
    assert pace["paceMultiplier"] == pytest.approx(0.0)
    assert pace["pauseForBreakEvenHours"] is None
    assert pace["accountExhaustionCount"] == 1
    assert pace["status"] == "ahead"


@pytest.mark.asyncio
async def test_dashboard_projections_weekly_credit_pace_smooths_displayed_gap(
    async_client,
    db_setup,
    monkeypatch: pytest.MonkeyPatch,
):
    fixed_now = datetime(2026, 5, 18, 12, 0, 0)
    monkeypatch.setattr("app.modules.dashboard.service.utcnow", lambda: fixed_now)
    reset_at = int(naive_utc_to_epoch(fixed_now + timedelta(days=5, hours=18)))

    settings_response = await async_client.put("/api/settings", json={"weeklyPaceSmoothingMinutes": 240})
    assert settings_response.status_code == 200

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)

        await accounts_repo.upsert(_make_account("acc_smoothed", "smoothed@example.com", plan_type="pro"))
        await usage_repo.add_entry(
            "acc_smoothed",
            0.0,
            window="secondary",
            window_minutes=10080,
            reset_at=reset_at,
            recorded_at=fixed_now - timedelta(hours=3),
        )
        await usage_repo.add_entry(
            "acc_smoothed",
            24.0,
            window="secondary",
            window_minutes=10080,
            reset_at=reset_at,
            recorded_at=fixed_now - timedelta(minutes=1),
        )

    response = await async_client.get("/api/dashboard/projections")
    assert response.status_code == 200
    payload = response.json()

    pace = payload["weeklyCreditPace"]
    assert pace["paceGapSmoothingMinutes"] == 240
    assert pace["actualUsedPercent"] == pytest.approx(24.0)
    assert pace["deltaPercent"] == pytest.approx(6.142, abs=0.01)
    assert pace["scheduleGapCredits"] == pytest.approx(_weekly("pro", 3_096.0 / 50_400.0), abs=1.0)
    assert pace["smoothedDeltaPercent"] == pytest.approx(-5.857, abs=0.01)
    assert pace["smoothedScheduleGapCredits"] == 0


@pytest.mark.asyncio
async def test_dashboard_projections_weekly_credit_pace_smoothing_resets_with_quota_window(
    async_client,
    db_setup,
    monkeypatch: pytest.MonkeyPatch,
):
    fixed_now = datetime(2026, 5, 18, 12, 0, 0)
    monkeypatch.setattr("app.modules.dashboard.service.utcnow", lambda: fixed_now)
    previous_reset_at = int(naive_utc_to_epoch(fixed_now - timedelta(minutes=5)))
    current_reset_at = int(naive_utc_to_epoch(fixed_now + timedelta(days=7)))

    settings_response = await async_client.put("/api/settings", json={"weeklyPaceSmoothingMinutes": 15})
    assert settings_response.status_code == 200

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)

        await accounts_repo.upsert(_make_account("acc_reset_smooth", "reset-smooth@example.com", plan_type="pro"))
        await usage_repo.add_entry(
            "acc_reset_smooth",
            99.0,
            window="secondary",
            window_minutes=10080,
            reset_at=previous_reset_at,
            recorded_at=fixed_now - timedelta(minutes=10),
        )
        await usage_repo.add_entry(
            "acc_reset_smooth",
            0.0,
            window="secondary",
            window_minutes=10080,
            reset_at=current_reset_at,
            recorded_at=fixed_now - timedelta(minutes=1),
        )

    response = await async_client.get("/api/dashboard/projections")
    assert response.status_code == 200
    payload = response.json()

    pace = payload["weeklyCreditPace"]
    assert pace["actualUsedPercent"] == pytest.approx(0.0)
    assert pace["smoothedDeltaPercent"] == pytest.approx(pace["deltaPercent"])
    assert pace["smoothedScheduleGapCredits"] == 0
    assert pace["status"] == "on_track"


@pytest.mark.asyncio
async def test_dashboard_projections_weekly_credit_pace_uses_configured_working_days(
    async_client,
    db_setup,
    monkeypatch: pytest.MonkeyPatch,
):
    fixed_now = datetime(2026, 5, 24, 12, 0, 0)
    monkeypatch.setattr("app.modules.dashboard.service.utcnow", lambda: fixed_now)
    reset_at = int(naive_utc_to_epoch(datetime(2026, 5, 25, 0, 0, 0)))

    settings_response = await async_client.put("/api/settings", json={"weeklyPaceWorkingDays": "0,1,2,3,4"})
    assert settings_response.status_code == 200

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)

        await accounts_repo.upsert(_make_account("acc_weekdays", "weekdays@example.com", plan_type="pro"))
        await usage_repo.add_entry(
            "acc_weekdays",
            80.0,
            window="secondary",
            window_minutes=10080,
            reset_at=reset_at,
            recorded_at=fixed_now - timedelta(minutes=1),
        )

    response = await async_client.get("/api/dashboard/projections")
    assert response.status_code == 200
    payload = response.json()

    pace = payload["weeklyCreditPace"]
    assert pace["accountCount"] == 1
    assert pace["actualUsedPercent"] == pytest.approx(80.0)
    assert pace["scheduledUsedPercent"] == pytest.approx(100.0)
    assert pace["scheduleGapCredits"] == 0
    assert pace["status"] == "on_track"


@pytest.mark.asyncio
async def test_dashboard_projections_compute_depletion_from_recent_db_history(async_client, db_setup):
    now = utcnow().replace(microsecond=0)

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)

        await accounts_repo.upsert(_make_account("acc_depletion", "depletion@example.com"))
        await usage_repo.add_entry(
            "acc_depletion",
            10.0,
            window="primary",
            window_minutes=60,
            reset_at=int(naive_utc_to_epoch(now + timedelta(minutes=45))),
            recorded_at=now - timedelta(minutes=20),
        )
        await usage_repo.add_entry(
            "acc_depletion",
            35.0,
            window="primary",
            window_minutes=60,
            reset_at=int(naive_utc_to_epoch(now + timedelta(minutes=45))),
            recorded_at=now - timedelta(minutes=5),
        )

    response = await async_client.get("/api/dashboard/projections")
    assert response.status_code == 200

    payload = response.json()
    assert payload["depletionPrimary"] is not None
    assert 0.0 <= payload["depletionPrimary"]["risk"] <= 1.0
    assert payload["depletionPrimary"]["riskLevel"] in {"safe", "warning", "danger", "critical"}


@pytest.mark.asyncio
async def test_dashboard_projections_weekly_only_depletion_uses_current_stream(async_client, db_setup):
    now = utcnow().replace(microsecond=0)
    reset_at = int(naive_utc_to_epoch(now + timedelta(minutes=30)))

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)

        await accounts_repo.upsert(_make_account("acc_weekly_depletion", "weekly@example.com", plan_type="free"))

        await usage_repo.add_entry(
            "acc_weekly_depletion",
            0.0,
            window="secondary",
            window_minutes=10080,
            reset_at=reset_at,
            recorded_at=now - timedelta(days=6, minutes=2),
        )
        await usage_repo.add_entry(
            "acc_weekly_depletion",
            5.0,
            window="secondary",
            window_minutes=10080,
            reset_at=reset_at,
            recorded_at=now - timedelta(days=6, minutes=1),
        )
        await usage_repo.add_entry(
            "acc_weekly_depletion",
            6.0,
            window="primary",
            window_minutes=10080,
            reset_at=reset_at,
            recorded_at=now - timedelta(minutes=2),
        )
        await usage_repo.add_entry(
            "acc_weekly_depletion",
            7.0,
            window="primary",
            window_minutes=10080,
            reset_at=reset_at,
            recorded_at=now - timedelta(minutes=1),
        )

    response = await async_client.get("/api/dashboard/projections")
    assert response.status_code == 200

    payload = response.json()
    assert payload["depletionSecondary"] is not None
    assert payload["depletionSecondary"]["risk"] == pytest.approx(0.08, abs=0.001)


@pytest.mark.asyncio
async def test_dashboard_routes_measure_dense_weekly_primary_stream(async_client, db_setup, monkeypatch):
    from app.db.models import UsageHistory
    from app.modules.dashboard.repository import DashboardRepository

    now = utcnow().replace(microsecond=0)
    monkeypatch.setattr("app.modules.dashboard.service.utcnow", lambda: now)
    fetched_counts = []
    real_fetch = DashboardRepository.bulk_usage_history_since

    async def record_fetch(self, *args, **kwargs):
        grouped = await real_fetch(self, *args, **kwargs)
        fetched_counts.append(sum(map(len, grouped.values())))
        return grouped

    monkeypatch.setattr(DashboardRepository, "bulk_usage_history_since", record_fetch)
    reset_at = naive_utc_to_epoch(now + timedelta(hours=84))
    async with SessionLocal() as session:
        await AccountsRepository(session).upsert(_make_account("dense", "dense@example.com", plan_type="pro"))
        # Whole-percent steps 20–90 minutes apart, ending with 75 flat polls. The older
        # outlier must be excluded from the fetch on either database backend.
        session.add_all(
            UsageHistory(
                account_id="dense",
                window="primary",
                window_minutes=10080,
                reset_at=reset_at,
                used_percent=0 if i < 0 else 50 + sum(i >= step for step in (30, 165, 195, 285, 375, 465)),
                recorded_at=now - timedelta(seconds=(540 - i) * 40),
            )
            for i in range(-1, 541)
        )
        await session.commit()

    for route in ("overview", "projections"):
        response = await async_client.get(f"/api/dashboard/{route}")
        assert response.status_code == 200
        payload = response.json()
        pace = payload["weeklyCreditPace"]
        assert pace["forecastBurnRateCreditsPerHour"] == pytest.approx(_weekly("pro", 0.01), rel=1e-12)
        assert pace["burnRateRecentCreditsPerHour"] == pace["forecastBurnRateCreditsPerHour"]
        if route == "projections":
            depletion = payload["depletionSecondary"]
            assert depletion["burnRate"] == pytest.approx(84 / 44, rel=1e-12)
            assert depletion["secondsUntilExhaustion"] == pytest.approx(44 * 3600, rel=1e-12)
    assert fetched_counts == [541, 541]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("timeframe", "expected_requests", "expected_bucket_count"),
    [
        ("1d", 1, 24),
        ("30d", 2, 30),
    ],
)
async def test_dashboard_overview_respects_selected_timeframe(
    async_client,
    db_setup,
    timeframe: str,
    expected_requests: int,
    expected_bucket_count: int,
):
    now = utcnow().replace(microsecond=0)

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)
        logs_repo = RequestLogsRepository(session)

        await accounts_repo.upsert(_make_account("acc_timeframe", "timeframe@example.com"))
        await usage_repo.add_entry(
            "acc_timeframe",
            20.0,
            window="primary",
            recorded_at=now - timedelta(minutes=5),
        )
        await usage_repo.add_entry(
            "acc_timeframe",
            40.0,
            window="secondary",
            recorded_at=now - timedelta(minutes=2),
        )
        await logs_repo.add_log(
            account_id="acc_timeframe",
            request_id="req_recent",
            model="gpt-5.1",
            input_tokens=100,
            output_tokens=50,
            latency_ms=50,
            status="success",
            error_code=None,
            conversation_id="conv-timeframe-recent",
            requested_at=now - timedelta(hours=3),
        )
        await logs_repo.add_log(
            account_id="acc_timeframe",
            request_id="req_old",
            model="gpt-5.1",
            input_tokens=200,
            output_tokens=100,
            latency_ms=50,
            status="error",
            error_code="rate_limit_exceeded",
            conversation_id="conv-timeframe-old",
            requested_at=now - timedelta(days=2),
        )

    response = await async_client.get(f"/api/dashboard/overview?timeframe={timeframe}")
    assert response.status_code == 200
    payload = response.json()

    assert payload["timeframe"]["key"] == timeframe
    assert payload["timeframe"]["bucketCount"] == expected_bucket_count
    assert all(len(series) == expected_bucket_count for series in payload["trends"].values())
    assert any(point["v"] > 0 for point in payload["trends"]["conversations"])
    assert payload["summary"]["metrics"]["requests"] == expected_requests
    assert payload["summary"]["metrics"]["conversations"] == expected_requests
    if timeframe == "1d":
        assert payload["summary"]["metrics"]["errorCount"] == 0
        assert payload["summary"]["metrics"]["topError"] is None
    else:
        assert payload["summary"]["metrics"]["errorCount"] == 1
        assert payload["summary"]["metrics"]["topError"] == "rate_limit_exceeded"


@pytest.mark.asyncio
async def test_dashboard_overview_error_rate_excludes_cancelled_requests(async_client, db_setup):
    """Regression for #1552: cancelled/client_disconnected terminals are
    normal agent lifecycle — they must not inflate the overview error rate
    or top error, and they surface as a distinct cancelled count."""
    now = utcnow().replace(microsecond=0)

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)
        logs_repo = RequestLogsRepository(session)

        await accounts_repo.upsert(_make_account("acc_cancelled", "cancelled@example.com"))
        await usage_repo.add_entry(
            "acc_cancelled",
            20.0,
            window="primary",
            recorded_at=now - timedelta(minutes=5),
        )
        await usage_repo.add_entry(
            "acc_cancelled",
            40.0,
            window="secondary",
            recorded_at=now - timedelta(minutes=2),
        )
        await logs_repo.add_log(
            account_id="acc_cancelled",
            request_id="req_cx_success",
            model="gpt-5.1",
            input_tokens=100,
            output_tokens=50,
            latency_ms=50,
            status="success",
            error_code=None,
            requested_at=now - timedelta(minutes=10),
        )
        # Cancelled rows dominate the window (multi-agent disconnect churn).
        for index in range(2):
            await logs_repo.add_log(
                account_id="acc_cancelled",
                request_id=f"req_cx_cancelled_{index}",
                model="gpt-5.1",
                input_tokens=10,
                output_tokens=0,
                latency_ms=20,
                status="cancelled",
                error_code="client_disconnected",
                requested_at=now - timedelta(minutes=20 + index),
            )
        await logs_repo.add_log(
            account_id="acc_cancelled",
            request_id="req_cx_error",
            model="gpt-5.1",
            input_tokens=10,
            output_tokens=0,
            latency_ms=20,
            status="error",
            error_code="upstream_500",
            requested_at=now - timedelta(minutes=30),
        )

    response = await async_client.get("/api/dashboard/overview")
    assert response.status_code == 200
    metrics = response.json()["summary"]["metrics"]

    assert metrics["requests"] == 4
    assert metrics["errorCount"] == 1
    assert metrics["errorRate"] == pytest.approx(0.25)
    assert metrics["cancelledCount"] == 2
    assert metrics["topError"] == "upstream_500"


@pytest.mark.asyncio
async def test_dashboard_overview_invalid_timeframe_returns_validation_error(async_client):
    response = await async_client.get("/api/dashboard/overview?timeframe=90d")
    assert response.status_code == 422

    payload = response.json()
    assert payload["error"]["code"] == "validation_error"


@pytest.mark.asyncio
async def test_dashboard_overview_summary_uses_exact_timeframe_even_when_trends_skip_partial_leading_bucket(
    async_client,
    db_setup,
    monkeypatch: pytest.MonkeyPatch,
):
    fixed_now = datetime(2026, 4, 3, 10, 37, 0)
    monkeypatch.setattr("app.modules.dashboard.service.utcnow", lambda: fixed_now)

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)
        logs_repo = RequestLogsRepository(session)

        await accounts_repo.upsert(_make_account("acc_partial", "partial@example.com"))
        await usage_repo.add_entry(
            "acc_partial",
            20.0,
            window="primary",
            recorded_at=fixed_now - timedelta(minutes=5),
        )
        await usage_repo.add_entry(
            "acc_partial",
            40.0,
            window="secondary",
            recorded_at=fixed_now - timedelta(minutes=2),
        )
        await logs_repo.add_log(
            account_id="acc_partial",
            request_id="req_partial_error",
            model="gpt-5.1",
            input_tokens=100,
            output_tokens=50,
            latency_ms=50,
            status="error",
            error_code="rate_limit_exceeded",
            requested_at=fixed_now - timedelta(hours=23, minutes=52),
        )

    response = await async_client.get("/api/dashboard/overview?timeframe=1d")
    assert response.status_code == 200

    payload = response.json()
    assert payload["summary"]["metrics"]["requests"] == 1
    assert payload["summary"]["metrics"]["tokens"] == 150
    assert payload["summary"]["metrics"]["errorCount"] == 1
    assert payload["summary"]["metrics"]["topError"] == "rate_limit_exceeded"
    assert all(point["v"] == 0 for point in payload["trends"]["requests"])


@pytest.mark.asyncio
async def test_dashboard_overview_includes_previous_window_summary_when_history_covers_full_cycle(
    async_client,
    db_setup,
    monkeypatch: pytest.MonkeyPatch,
):
    fixed_now = datetime(2026, 4, 3, 10, 37, 0)
    monkeypatch.setattr("app.modules.dashboard.service.utcnow", lambda: fixed_now)

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)
        logs_repo = RequestLogsRepository(session)

        await accounts_repo.upsert(_make_account("acc_compare", "compare@example.com"))
        await usage_repo.add_entry(
            "acc_compare",
            20.0,
            window="primary",
            recorded_at=fixed_now - timedelta(minutes=5),
        )
        await usage_repo.add_entry(
            "acc_compare",
            40.0,
            window="secondary",
            recorded_at=fixed_now - timedelta(minutes=2),
        )
        await logs_repo.add_log(
            account_id="acc_compare",
            request_id="req_compare_coverage",
            model="gpt-5.1",
            input_tokens=1,
            output_tokens=0,
            latency_ms=50,
            status="success",
            error_code=None,
            requested_at=fixed_now - timedelta(days=2, minutes=1),
        )
        await logs_repo.add_log(
            account_id="acc_compare",
            request_id="req_compare_previous",
            model="gpt-5.1",
            input_tokens=200,
            output_tokens=100,
            latency_ms=50,
            status="success",
            error_code=None,
            requested_at=fixed_now - timedelta(days=1, hours=1),
        )
        await logs_repo.add_log(
            account_id="acc_compare",
            request_id="req_compare_current",
            model="gpt-5.1",
            input_tokens=100,
            output_tokens=50,
            latency_ms=50,
            status="success",
            error_code=None,
            requested_at=fixed_now - timedelta(hours=2),
        )

    response = await async_client.get("/api/dashboard/overview?timeframe=1d")
    assert response.status_code == 200

    payload = response.json()
    assert payload["summary"]["metrics"]["requests"] == 1
    assert payload["summary"]["metrics"]["tokens"] == 150
    assert payload["summary"]["comparison"] == {
        "canCompare": True,
        "previous": {
            "requests": 1,
            "tokens": 300,
            "costUsd": pytest.approx(0.00125),
            "allowanceCredits": pytest.approx(0.03125),
        },
    }


@pytest.mark.asyncio
async def test_dashboard_overview_hides_previous_window_summary_when_history_does_not_cover_full_cycle(
    async_client,
    db_setup,
    monkeypatch: pytest.MonkeyPatch,
):
    fixed_now = datetime(2026, 4, 3, 10, 37, 0)
    monkeypatch.setattr("app.modules.dashboard.service.utcnow", lambda: fixed_now)

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)
        logs_repo = RequestLogsRepository(session)

        await accounts_repo.upsert(_make_account("acc_partial_compare", "partial-compare@example.com"))
        await usage_repo.add_entry(
            "acc_partial_compare",
            20.0,
            window="primary",
            recorded_at=fixed_now - timedelta(minutes=5),
        )
        await usage_repo.add_entry(
            "acc_partial_compare",
            40.0,
            window="secondary",
            recorded_at=fixed_now - timedelta(minutes=2),
        )
        await logs_repo.add_log(
            account_id="acc_partial_compare",
            request_id="req_partial_previous",
            model="gpt-5.1",
            input_tokens=200,
            output_tokens=100,
            latency_ms=50,
            status="success",
            error_code=None,
            requested_at=fixed_now - timedelta(days=1, hours=1),
        )
        await logs_repo.add_log(
            account_id="acc_partial_compare",
            request_id="req_partial_current",
            model="gpt-5.1",
            input_tokens=100,
            output_tokens=50,
            latency_ms=50,
            status="success",
            error_code=None,
            requested_at=fixed_now - timedelta(hours=2),
        )

    response = await async_client.get("/api/dashboard/overview?timeframe=1d")
    assert response.status_code == 200

    payload = response.json()
    assert payload["summary"]["comparison"]["canCompare"] is False


@pytest.mark.asyncio
async def test_dashboard_overview_exposes_zero_previous_window_totals_when_full_cycle_has_no_usage(
    async_client,
    db_setup,
    monkeypatch: pytest.MonkeyPatch,
):
    fixed_now = datetime(2026, 4, 3, 10, 37, 0)
    monkeypatch.setattr("app.modules.dashboard.service.utcnow", lambda: fixed_now)

    async with SessionLocal() as session:
        accounts_repo = AccountsRepository(session)
        usage_repo = UsageRepository(session)
        logs_repo = RequestLogsRepository(session)

        await accounts_repo.upsert(_make_account("acc_zero_compare", "zero-compare@example.com"))
        await usage_repo.add_entry(
            "acc_zero_compare",
            20.0,
            window="primary",
            recorded_at=fixed_now - timedelta(minutes=5),
        )
        await usage_repo.add_entry(
            "acc_zero_compare",
            40.0,
            window="secondary",
            recorded_at=fixed_now - timedelta(minutes=2),
        )
        await logs_repo.add_log(
            account_id="acc_zero_compare",
            request_id="req_zero_coverage",
            model="gpt-5.1",
            input_tokens=1,
            output_tokens=0,
            latency_ms=50,
            status="success",
            error_code=None,
            requested_at=fixed_now - timedelta(days=2, minutes=1),
        )
        await logs_repo.add_log(
            account_id="acc_zero_compare",
            request_id="req_zero_current",
            model="gpt-5.1",
            input_tokens=100,
            output_tokens=50,
            latency_ms=50,
            status="success",
            error_code=None,
            requested_at=fixed_now - timedelta(hours=2),
        )

    response = await async_client.get("/api/dashboard/overview?timeframe=1d")
    assert response.status_code == 200

    payload = response.json()
    assert payload["summary"]["comparison"] == {
        "canCompare": True,
        "previous": {
            "requests": 0,
            "tokens": 0,
            "costUsd": 0.0,
            "allowanceCredits": 0.0,
        },
    }
