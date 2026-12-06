from datetime import datetime, timedelta

import pytest

from app.core.usage.allowance import ALLOWANCE_RULE_VERSION
from app.core.utils.time import naive_utc_to_epoch, utcnow
from app.db.models import Account, DashboardSettings, RequestLog, UsageHistory
from app.db.session import SessionLocal
from app.modules.accounts.repository import AccountsRepository

pytestmark = pytest.mark.integration


async def test_calibrate_retained_windows_and_select_effective_capacity(async_client, monkeypatch):
    now = datetime(2027, 1, 1)
    monkeypatch.setattr("app.modules.accounts.weekly_calibration.utcnow", lambda: now)
    monkeypatch.setattr("app.modules.dashboard.service.utcnow", lambda: now)
    account_id = "measured"
    async with SessionLocal() as session:
        session.add(
            Account(
                id=account_id,
                email="measured@example.test",
                plan_type="plus",
                access_token_encrypted=b"",
                refresh_token_encrypted=b"",
                id_token_encrypted=b"",
                last_refresh=utcnow(),
                quota_monthly_credits=45000,
                quota_tier_multiplier_expires_at=utcnow() + timedelta(days=2),
            )
        )
        await session.flush()
        # Two good windows, one external-use outlier, one with too many
        # unpriced tokens, one with stale prices, and one below the noise floor.
        for weeks, credits, unknown, delta in [
            (1, 800, 0, 10),
            (2, 1000, 5, 10),
            (3, 50, 0, 10),
            (4, 9000, 6, 10),
            (5, 5000, 0, 10),
            (6, 6000, 0, 7),
            (7, 5000, 0, 10),
        ]:
            start = now - timedelta(weeks=weeks)
            end = start + timedelta(days=1)
            reset = naive_utc_to_epoch(start + timedelta(days=6))
            for at, offset, pct in [(start, 0, 20), (end, 5, 20 + delta)]:
                session.add(
                    UsageHistory(
                        account_id=account_id,
                        window="primary" if weeks == 2 else "secondary",
                        window_minutes=10080,
                        recorded_at=at,
                        reset_at=reset + offset,
                        used_percent=pct,
                    )
                )
            if weeks == 7:
                for hours, balance in [(1, 50), (12, 40)]:
                    session.add(
                        UsageHistory(
                            account_id=account_id,
                            window="primary",
                            window_minutes=300,
                            recorded_at=start + timedelta(hours=hours),
                            used_percent=15,
                            credits_balance=balance,
                        )
                    )
            for kind, amount, tokens, deleted in [
                ("normal", credits, 95, False),
                ("normal", None, unknown, False),
                ("warmup", 10000, 1, False),
                ("limit_warmup", 10000, 1, False),
                ("normal", 10000, 1, True),
            ]:
                session.add(
                    RequestLog(
                        account_id=account_id,
                        request_id=f"{weeks}-{kind}-{amount}",
                        model="test",
                        status="success",
                        request_kind=kind,
                        input_tokens=tokens,
                        requested_at=start + timedelta(hours=1),
                        deleted_at=end if deleted else None,
                        allowance_credits=amount,
                        allowance_rule_version="old" if weeks == 5 else ALLOWANCE_RULE_VERSION,
                    )
                )
        await session.commit()
    path = f"/api/accounts/{account_id}"
    assert (await async_client.post(path + "/calibrate-capacity")).status_code == 200
    [account] = (await async_client.get("/api/accounts")).json()["accounts"]
    assert account["calibratedWeeklyCapacityCredits"] == 9000
    assert account["calibratedWeeklyWindowCount"] == 2
    assert account["calibratedWeeklyConfidence"] == "medium"
    assert account["calibratedWeeklyRuleVersion"] == ALLOWANCE_RULE_VERSION
    assert account["effectiveWeeklyCapacitySource"] == "override"
    assert account["capacityCreditsSecondary"] == 10500
    assert account["quotaTierMultiplierExpiresAt"] is not None
    assert (await async_client.put(path + "/quota-tier", json={"quotaMonthlyCredits": None})).status_code == 200
    [account] = (await async_client.get("/api/accounts")).json()["accounts"]
    assert account["effectiveWeeklyCapacitySource"] == "calibrated"
    assert account["capacityCreditsSecondary"] == 9000
    async with SessionLocal() as session:
        session.add(
            UsageHistory(
                account_id=account_id,
                window="secondary",
                window_minutes=10080,
                used_percent=40,
                recorded_at=now,
                reset_at=naive_utc_to_epoch(now + timedelta(days=3)),
            )
        )
        await session.commit()
    overview = (await async_client.get("/api/dashboard/overview")).json()
    assert overview["summary"]["secondaryWindow"]["capacityCredits"] == 9000
    assert overview["weeklyCreditPace"]["totalFullCredits"] == 9000


async def test_plan_change_invalidates_calibration_and_excludes_pre_change_windows(async_client, monkeypatch):
    now = datetime(2027, 1, 1)
    monkeypatch.setattr("app.modules.accounts.weekly_calibration.utcnow", lambda: now)
    monkeypatch.setattr("app.modules.accounts.repository.utcnow", lambda: now - timedelta(days=10))
    account_id = "downgraded"
    async with SessionLocal() as session:
        session.add(
            Account(
                id=account_id,
                email="downgraded@example.test",
                plan_type="pro",
                access_token_encrypted=b"a",
                refresh_token_encrypted=b"r",
                id_token_encrypted=b"i",
                last_refresh=now - timedelta(days=30),
            )
        )
        await session.flush()
        # Two Pro windows before the plan change (35,000 credits/week) and one
        # Plus window after the plan change (1,800 credits/week).
        for days_ago, credits in [(24, 3500), (17, 3500), (5, 180)]:
            start = now - timedelta(days=days_ago)
            end = start + timedelta(days=1)
            reset = naive_utc_to_epoch(start + timedelta(days=6))
            for at, pct in [(start, 10), (end, 20)]:
                session.add(
                    UsageHistory(
                        account_id=account_id,
                        window="secondary",
                        window_minutes=10080,
                        recorded_at=at,
                        reset_at=reset,
                        used_percent=pct,
                    )
                )
            session.add(
                RequestLog(
                    account_id=account_id,
                    request_id=f"plan-change-{days_ago}",
                    model="test",
                    status="success",
                    request_kind="normal",
                    input_tokens=100,
                    requested_at=start + timedelta(hours=1),
                    allowance_credits=credits,
                    allowance_rule_version=ALLOWANCE_RULE_VERSION,
                )
            )
        await session.commit()

    # Calibrate while on Pro.
    assert (await async_client.post(f"/api/accounts/{account_id}/calibrate-capacity")).status_code == 200
    [account] = (await async_client.get("/api/accounts")).json()["accounts"]
    assert account["calibratedWeeklyCapacityCredits"] == 35000
    assert account["effectiveWeeklyCapacitySource"] == "calibrated"

    # Downgrade to Plus via metadata sync (same path used by UsageUpdater).
    async with SessionLocal() as session:
        assert await AccountsRepository(session).update_account_metadata(account_id, plan_type="plus")

    # Immediately falls back to Plus plan default instead of keeping 35k Pro calibration.
    [account] = (await async_client.get("/api/accounts")).json()["accounts"]
    assert account["planType"] == "plus"
    assert account["calibratedWeeklyCapacityCredits"] is None
    assert account["effectiveWeeklyCapacitySource"] == "plan_default"
    assert account["capacityCreditsSecondary"] == 1764.0

    # Recalibration excludes the two pre-change Pro windows, seeing only the one post-change window.
    assert (await async_client.post(f"/api/accounts/{account_id}/calibrate-capacity")).status_code == 200
    [account] = (await async_client.get("/api/accounts")).json()["accounts"]
    assert account["calibratedWeeklyCapacityCredits"] == 1800
    assert account["calibratedWeeklyWindowCount"] == 1
    assert account["calibratedWeeklyConfidence"] == "low"
    assert account["effectiveWeeklyCapacitySource"] == "plan_default"
    assert account["capacityCreditsSecondary"] == 1764.0


async def test_calibration_excludes_stretches_crossing_request_log_retention_frontier(async_client, monkeypatch):
    now = datetime(2027, 1, 1)
    monkeypatch.setattr("app.modules.accounts.weekly_calibration.utcnow", lambda: now)
    account_id = "retained"
    async with SessionLocal() as session:
        settings = await session.get(DashboardSettings, 1)
        if settings is None:
            session.add(DashboardSettings(id=1, request_log_retention_days=30, usage_history_retention_days=45))
        else:
            settings.request_log_retention_days = 30
            settings.usage_history_retention_days = 45
        session.add(
            Account(
                id=account_id,
                email="retained@example.test",
                plan_type="plus",
                access_token_encrypted=b"a",
                refresh_token_encrypted=b"r",
                id_token_encrypted=b"i",
                last_refresh=now - timedelta(days=40),
            )
        )
        await session.flush()
        # One straddling stretch (starts 33d ago, ends 28d ago) whose early request logs
        # were pruned (only 400 of 800 credits remain), plus one intact stretch (10d ago, 800 credits).
        for idx, (start_days_ago, end_days_ago, req_days_ago, credits) in enumerate(
            [
                (33, 28, 29, 400),
                (10, 8, 9, 800),
            ]
        ):
            start = now - timedelta(days=start_days_ago)
            end = now - timedelta(days=end_days_ago)
            reset = naive_utc_to_epoch(start + timedelta(days=6))
            for at, pct in [(start, 10), (end, 20)]:
                session.add(
                    UsageHistory(
                        account_id=account_id,
                        window="secondary",
                        window_minutes=10080,
                        recorded_at=at,
                        reset_at=reset,
                        used_percent=pct,
                    )
                )
            session.add(
                RequestLog(
                    account_id=account_id,
                    request_id=f"retention-{idx}",
                    model="test",
                    status="success",
                    request_kind="normal",
                    input_tokens=100,
                    requested_at=now - timedelta(days=req_days_ago),
                    allowance_credits=credits,
                    allowance_rule_version=ALLOWANCE_RULE_VERSION,
                )
            )
        await session.commit()

    assert (await async_client.post(f"/api/accounts/{account_id}/calibrate-capacity")).status_code == 200
    [account] = (await async_client.get("/api/accounts")).json()["accounts"]
    # Only the intact 8,000-credit window survives; the half-pruned 4,000-credit straddling stretch is excluded.
    assert account["calibratedWeeklyCapacityCredits"] == 8000
    assert account["calibratedWeeklyWindowCount"] == 1
    assert account["calibratedWeeklyConfidence"] == "low"
    assert account["effectiveWeeklyCapacitySource"] == "plan_default"
