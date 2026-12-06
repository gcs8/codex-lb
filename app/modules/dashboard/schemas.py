from __future__ import annotations

from datetime import datetime
from typing import List, Literal

from pydantic import Field

from app.modules.accounts.schemas import AccountSummary
from app.modules.shared.schemas import DashboardModel
from app.modules.usage.schemas import MetricsTrends, UsageWindow, UsageWindowResponse

DashboardOverviewTimeframeKey = Literal["1d", "7d", "30d"]


class DashboardOverviewTimeframe(DashboardModel):
    key: DashboardOverviewTimeframeKey
    window_minutes: int = Field(alias="windowMinutes")
    bucket_seconds: int = Field(alias="bucketSeconds")
    bucket_count: int = Field(alias="bucketCount")


class DashboardUsageCost(DashboardModel):
    currency: str
    total_usd: float = Field(alias="totalUsd")
    allowance_credits: float = 0.0


class DashboardUsageMetrics(DashboardModel):
    requests: int | None = None
    tokens: int | None = None
    conversations: int = 0
    conversation_requests: int = 0
    sessions: int = 0
    session_requests: int = 0
    cached_input_tokens: int | None = Field(default=None, alias="cachedInputTokens")
    error_rate: float | None = Field(default=None, alias="errorRate")
    error_count: int | None = Field(default=None, alias="errorCount")
    cancelled_count: int | None = Field(default=None, alias="cancelledCount")
    top_error: str | None = None


class DashboardMetricsComparisonPrevious(DashboardModel):
    requests: int
    tokens: int
    cost_usd: float = Field(alias="costUsd")
    allowance_credits: float = 0.0


class DashboardMetricsComparison(DashboardModel):
    can_compare: bool = Field(alias="canCompare")
    previous: DashboardMetricsComparisonPrevious


class DashboardMonthlyWindow(DashboardModel):
    account_count: int
    window_minutes: int
    reset_at: datetime | None
    remaining_percent: float
    capacity_credits: float | None
    remaining_credits: float | None


class DashboardCreditReserves(DashboardModel):
    available_reset_credits: int = 0
    nearest_reset_credit_expires_at: datetime | None = None
    purchased_credits: float = 0
    purchased_account_count: int = 0
    has_unlimited_purchased_credits: bool = False


class DashboardOverviewSummary(DashboardModel):
    credit_reserves: DashboardCreditReserves = Field(default_factory=DashboardCreditReserves)
    primary_window: UsageWindow
    secondary_window: UsageWindow | None = None
    monthly_window: DashboardMonthlyWindow | None = None
    cost: DashboardUsageCost
    metrics: DashboardUsageMetrics | None = None
    comparison: DashboardMetricsComparison | None = None


class DashboardUsageWindows(DashboardModel):
    primary: UsageWindowResponse
    secondary: UsageWindowResponse | None = None


class DepletionResponse(DashboardModel):
    risk: float
    risk_level: str  # "safe" | "warning" | "danger" | "critical"
    burn_rate: float
    safe_usage_percent: float
    projected_exhaustion_at: datetime | None = None
    seconds_until_exhaustion: float | None = None


WeeklyCreditPaceStatus = Literal["behind", "on_track", "ahead", "danger"]
WeeklyCreditPaceConfidence = Literal["high", "medium", "low"]
WeeklyCreditRunwayStatus = Literal["safe", "tight", "runs_dry"]


class WeeklyCreditResetEvent(DashboardModel):
    at: datetime
    credits_returned: float


class WeeklyCreditApiKeyAttribution(DashboardModel):
    api_key_id: str | None = None
    name: str
    requests: int
    billable_tokens: int
    cached_tokens: int
    dominant_model: str


class WeeklyCreditPaceResponse(DashboardModel):
    total_full_credits: float
    # Monthly-quota equivalent of the 7-day pool (weekly x 30/7), for display.
    total_full_credits_monthly_equivalent: float | None = None
    total_actual_remaining_credits: float
    total_expected_remaining_credits: float
    actual_used_percent: float
    scheduled_used_percent: float
    delta_percent: float
    schedule_gap_credits: float
    smoothed_delta_percent: float
    smoothed_schedule_gap_credits: float
    pace_gap_smoothing_minutes: int
    # Legacy frontend field name kept as an alias-compatible value for one release.
    over_plan_credits: float
    projected_shortfall_credits: float
    pause_for_break_even_hours: float | None = None
    pace_multiplier: float | None = None
    throttle_to_percent: float | None = None
    reduce_by_percent: float | None = None
    pro_account_equivalent_to_cover_over_plan: float | None = None
    pro_accounts_to_cover_over_plan: int | None = None
    projected_depletion_hours: float | None = None
    projected_minimum_remaining_credits: float | None = None
    forecast_burn_rate_credits_per_hour: float | None = None
    scheduled_burn_rate_credits_per_hour: float
    headroom_percent: float
    headroom_credits: float
    burn_rate_recent_credits_per_hour: float | None = None
    depletion_eta_hours: float | None = None
    next_relief_in_hours: float
    next_relief_credits: float
    reset_events: list[WeeklyCreditResetEvent] = Field(default_factory=list)
    runway_status: WeeklyCreditRunwayStatus
    account_exhaustion_count: int = 0
    saturated_account_count: int
    top_api_keys: list[WeeklyCreditApiKeyAttribution] = Field(default_factory=list)
    add_pro_accounts: int | None = None
    status: WeeklyCreditPaceStatus
    account_count: int
    stale_account_count: int = 0
    inactive_account_count: int = 0
    confidence: WeeklyCreditPaceConfidence = "low"


class DashboardUsageSyncResponse(DashboardModel):
    last_sync_at: datetime | None = None


class DashboardOverviewResponse(DashboardUsageSyncResponse):
    timeframe: DashboardOverviewTimeframe
    accounts: List[AccountSummary] = Field(default_factory=list)
    summary: DashboardOverviewSummary
    windows: DashboardUsageWindows
    trends: MetricsTrends
    depletion_primary: DepletionResponse | None = None
    depletion_secondary: DepletionResponse | None = None
    weekly_credit_pace: WeeklyCreditPaceResponse | None = None


class DashboardProjectionsResponse(DashboardModel):
    depletion_primary: DepletionResponse | None = None
    depletion_secondary: DepletionResponse | None = None
    weekly_credit_pace: WeeklyCreditPaceResponse | None = None
