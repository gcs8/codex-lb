from datetime import UTC, datetime, timedelta

import pytest

from app.core.usage.allowance import subscription_allowance_credits
from app.core.usage.pricing import UsageTokens, calculate_cost_from_usage, get_pricing_for_model

CUTOFF = datetime(2026, 10, 11, tzinfo=UTC)


def test_sol_long_context_exemption_uses_request_time():
    usage = UsageTokens(300_000, 100_000, 100_000)
    before = CUTOFF - timedelta(microseconds=1)
    assert subscription_allowance_credits("gpt-6.1-sol", usage, None, before) == pytest.approx(2.32 / 0.04)
    assert subscription_allowance_credits("gpt-6.1-sol", usage, None, CUTOFF) == pytest.approx(1.41 / 0.04)
    assert subscription_allowance_credits("unknown", usage, None, CUTOFF) is None


@pytest.mark.parametrize(
    "tier,allowance,api",
    [(None, 1, 1), ("default", 1, 1), ("flex", 0.5, 0.5), ("fast", 2.5, 2), ("priority", 2.5, 2), ("ultrafast", 8, 6)],
)
def test_allowance_service_tiers_are_independent_of_api_prices(tier, allowance, api):
    usage = UsageTokens(100_000, 0)
    resolved = get_pricing_for_model("gpt-6-astra")
    assert resolved is not None
    assert calculate_cost_from_usage(usage, resolved[1], service_tier=tier) == pytest.approx(api)
    assert subscription_allowance_credits("gpt-6-astra", usage, tier, CUTOFF) == pytest.approx(allowance / 0.04)
