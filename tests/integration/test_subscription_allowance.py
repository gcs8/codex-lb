from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.utils.time import utcnow
from app.db.models import (
    AccountUsageRollup,
    ApiKey,
    ApiKeyUsageRollup,
    RequestDemandQuarterRollup,
    RequestReportHourlyRollup,
    RequestUsageHourlyRollup,
)
from app.db.session import SessionLocal
from app.modules.accounts.usage_rollup import run_fold_pass
from app.modules.accounts.usage_time_rollup import run_hourly_fold_pass
from app.modules.reports.rollup import run_report_fold_pass
from app.modules.request_logs.repository import RequestLogsRepository
from tests.integration.test_reports_api import _make_account

pytestmark = pytest.mark.integration


async def test_request_allowance_reaches_folds_and_dashboard_reports_and_key_apis(async_client):
    now = utcnow()
    requested = now - timedelta(hours=5)
    async with SessionLocal() as session:
        session.add(_make_account("acct", "fixture@example.com"))
        session.add(ApiKey(id="key", name="Fixture", key_hash="fixture", key_prefix="fixture"))
        await session.commit()
        log = await RequestLogsRepository(session).add_log(
            account_id="acct",
            request_id="allowance",
            api_key_id="key",
            requested_at=requested,
            model="gpt-6.1-sol",
            service_tier="fast",
            input_tokens=300_000,
            output_tokens=0,
            latency_ms=10,
            status="success",
            error_code=None,
        )
        assert log.allowance_credits == pytest.approx(37.5)
        assert log.cost_usd == pytest.approx(2.4)

    await run_fold_pass(now=now)
    await run_hourly_fold_pass(now=now)
    await run_report_fold_pass(now=now)
    async with SessionLocal() as session:
        for model in (
            AccountUsageRollup,
            ApiKeyUsageRollup,
            RequestUsageHourlyRollup,
            RequestReportHourlyRollup,
            RequestDemandQuarterRollup,
        ):
            assert await session.scalar(select(model.allowance_credits)) == pytest.approx(37.5)

    overview = (await async_client.get("/api/dashboard/overview")).json()
    usage = (await async_client.get("/api/usage/summary")).json()
    report = (
        await async_client.get(
            "/api/reports",
            params={
                "start_date": requested.date().isoformat(),
                "end_date": requested.date().isoformat(),
                "api_key_id": "key",
            },
        )
    ).json()
    key = (await async_client.get("/api/api-keys/key/usage-7d")).json()
    for row, usd in (
        (overview["summary"]["cost"], "totalUsd"),
        (usage["cost"], "totalUsd7d"),
        (report["summary"], "totalCostUsd"),
        (report["daily"][0], "costUsd"),
        (report["byAccount"][0], "costUsd"),
        (key, "totalCostUsd"),
        (key["accountCosts"][0], "costUsd"),
    ):
        assert row["allowanceCredits"] == pytest.approx(37.5)
        assert row[usd] == pytest.approx(2.4)
