"""Subscription allowance estimates, independent of API-equivalent tier pricing."""

from dataclasses import replace
from datetime import UTC, datetime

from app.core.usage.logs import usage_tokens_from_log
from app.core.usage.pricing import UsageTokens, calculate_cost_from_usage, get_pricing_for_model
from app.db.models import RequestLog

ALLOWANCE_RULE_VERSION = "2026-10-11"
_SOL_EXEMPT_FROM = datetime(2026, 10, 11, tzinfo=UTC)
_ALLOWANCE_MULTIPLIERS = {"flex": 0.5, "fast": 2.5, "priority": 2.5, "ultrafast": 8.0}


def subscription_allowance_credits(
    model: str | None, usage: UsageTokens | None, service_tier: str | None, requested_at: datetime
) -> float | None:
    resolved = get_pricing_for_model(model) if model and usage else None
    if resolved is None:
        return None
    canonical, price = resolved
    timestamp = requested_at if requested_at.tzinfo else requested_at.replace(tzinfo=UTC)
    if canonical == "gpt-6.1-sol" and timestamp >= _SOL_EXEMPT_FROM:
        price = replace(price, long_context_threshold_tokens=None)
    base = calculate_cost_from_usage(usage, price)
    multiplier = _ALLOWANCE_MULTIPLIERS.get((service_tier or "").strip().lower(), 1.0)
    return None if base is None else base / 0.04 * multiplier


def allowance_from_log(log: RequestLog) -> float | None:
    if log.model_source_id is not None or log.model_source_kind not in (None, "subscription"):
        return None
    return subscription_allowance_credits(log.model, usage_tokens_from_log(log), log.service_tier, log.requested_at)
