from datetime import datetime, timedelta

import pytest

from app.core.usage.allowance import ALLOWANCE_RULE_VERSION
from app.core.utils.time import naive_utc_to_epoch, utcnow
from app.db.models import Account, RequestLog, UsageHistory
from app.db.session import SessionLocal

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
