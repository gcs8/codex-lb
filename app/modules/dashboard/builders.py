from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

from app.core import usage as usage_core
from app.core.usage.types import UsageWindowRow
from app.core.utils.time import to_utc_naive
from app.db.models import Account
from app.modules.accounts.schemas import AccountSummary
from app.modules.dashboard.schemas import (
    DashboardCreditReserves,
    DashboardMetricsComparison,
    DashboardMonthlyWindow,
    DashboardOverviewSummary,
    DashboardOverviewTimeframe,
    DashboardOverviewTimeframeKey,
    DashboardUsageCost,
    DashboardUsageMetrics,
)
from app.modules.dashboard.weekly_pace import PACE_ELIGIBLE_ACCOUNT_STATUSES
from app.modules.usage.builders import (
    ActivityCostSummary,
    ActivityMetricsSummary,
    build_usage_window_summary_model,
)


@dataclass(frozen=True)
class DashboardOverviewTimeframeConfig:
    key: DashboardOverviewTimeframeKey
    window_minutes: int
    bucket_seconds: int
    bucket_count: int


_OVERVIEW_TIMEFRAME_CONFIGS: dict[DashboardOverviewTimeframeKey, DashboardOverviewTimeframeConfig] = {
    "1d": DashboardOverviewTimeframeConfig(
        key="1d",
        window_minutes=1440,
        bucket_seconds=3600,
        bucket_count=24,
    ),
    "7d": DashboardOverviewTimeframeConfig(
        key="7d",
        window_minutes=10080,
        bucket_seconds=21600,
        bucket_count=28,
    ),
    "30d": DashboardOverviewTimeframeConfig(
        key="30d",
        window_minutes=43200,
        bucket_seconds=86400,
        bucket_count=30,
    ),
}


def resolve_overview_timeframe(
    key: DashboardOverviewTimeframeKey,
) -> DashboardOverviewTimeframeConfig:
    return _OVERVIEW_TIMEFRAME_CONFIGS[key]


def build_overview_timeframe(
    config: DashboardOverviewTimeframeConfig,
) -> DashboardOverviewTimeframe:
    return DashboardOverviewTimeframe(
        key=config.key,
        windowMinutes=config.window_minutes,
        bucketSeconds=config.bucket_seconds,
        bucketCount=config.bucket_count,
    )


def _credit_reserves(accounts: list[AccountSummary]) -> DashboardCreditReserves:
    reserves = DashboardCreditReserves()
    expiries = []
    for account in accounts:
        if account.status not in PACE_ELIGIBLE_ACCOUNT_STATUSES:
            continue
        if account.available_reset_credits > 0:
            reserves.available_reset_credits += account.available_reset_credits
            if account.reset_credit_nearest_expires_at is not None:
                expiries.append(to_utc_naive(account.reset_credit_nearest_expires_at))
        balance = account.credits_balance
        if account.credits_unlimited:
            reserves.has_unlimited_purchased_credits = True
            reserves.purchased_account_count += 1
        elif balance is not None and isfinite(balance) and balance > 0:
            reserves.purchased_credits += balance
            reserves.purchased_account_count += 1
        elif account.credits_has and balance is None:
            reserves.purchased_account_count += 1

    reserves.nearest_reset_credit_expires_at = min(expiries, default=None)
    return reserves


def _monthly_window(accounts: list[AccountSummary]) -> DashboardMonthlyWindow | None:
    # Account summaries already discard monthly samples superseded by a plan change.
    monthly = [account for account in accounts if account.window_minutes_monthly is not None]
    percents = [
        a.usage.monthly_remaining_percent for a in monthly if a.usage and a.usage.monthly_remaining_percent is not None
    ]
    if not percents:
        return None

    capacities = [a.capacity_credits_monthly for a in monthly if a.capacity_credits_monthly is not None]
    remaining = [a.remaining_credits_monthly for a in monthly if a.remaining_credits_monthly is not None]
    capacity = sum(capacities) if len(capacities) == len(monthly) else None
    credits = sum(remaining) if len(remaining) == len(monthly) else None
    durations = {a.window_minutes_monthly for a in monthly if a.window_minutes_monthly is not None}
    remaining_percent = 100 * credits / capacity if capacity and credits is not None else sum(percents) / len(percents)
    return DashboardMonthlyWindow(
        account_count=len(monthly),
        window_minutes=durations.pop() if len(durations) == 1 else usage_core.DEFAULT_WINDOW_MINUTES_MONTHLY,
        reset_at=min((a.reset_at_monthly for a in monthly if a.reset_at_monthly is not None), default=None),
        remaining_percent=remaining_percent,
        capacity_credits=capacity,
        remaining_credits=credits,
    )


def build_dashboard_overview_summary(
    *,
    accounts: list[Account],
    account_summaries: list[AccountSummary],
    primary_rows: list[UsageWindowRow],
    secondary_rows: list[UsageWindowRow],
    activity_cost: ActivityCostSummary,
    activity_metrics: ActivityMetricsSummary,
    comparison: DashboardMetricsComparison | None = None,
) -> DashboardOverviewSummary:
    account_map = {account.id: account for account in accounts}
    primary_summary = usage_core.summarize_usage_window(primary_rows, account_map, "primary")
    secondary_summary = usage_core.summarize_usage_window(secondary_rows, account_map, "secondary")

    primary_window = build_usage_window_summary_model(usage_core.normalize_usage_window(primary_summary))
    secondary_window = build_usage_window_summary_model(usage_core.normalize_usage_window(secondary_summary))

    return DashboardOverviewSummary(
        credit_reserves=_credit_reserves(account_summaries),
        monthly_window=_monthly_window(account_summaries),
        primary_window=primary_window,
        secondary_window=secondary_window,
        cost=DashboardUsageCost(
            currency=activity_cost.currency,
            totalUsd=activity_cost.total_usd,
            allowance_credits=activity_cost.allowance_credits,
        ),
        metrics=DashboardUsageMetrics.model_validate(
            {
                "requests": activity_metrics.requests,
                "tokens": activity_metrics.tokens,
                "cached_input_tokens": activity_metrics.cached_input_tokens,
                "error_rate": activity_metrics.error_rate,
                "error_count": activity_metrics.error_count,
                "cancelled_count": activity_metrics.cancelled_count,
                "top_error": activity_metrics.top_error,
                "conversations": activity_metrics.conversation_count,
                "conversation_requests": activity_metrics.conversation_request_count,
                "sessions": activity_metrics.session_count,
                "session_requests": activity_metrics.session_request_count,
            }
        ),
        comparison=comparison,
    )
