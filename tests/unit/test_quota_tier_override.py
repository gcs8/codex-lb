"""Owner overrides take precedence over plan-derived weekly capacity."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from app.core.usage import (
    capacity_for_account,
    capacity_for_plan,
    effective_quota_tier_multiplier,
    plan_quota_tier_multiplier,
)
from app.db.models import Account

NOW = datetime(2026, 10, 15, 12, 0, 0)


def _account(plan: str, multiplier: float | None = None, expires_at: datetime | None = None) -> Account:
    return Account(
        id=f"acc-{plan}",
        email=f"{plan}@example.com",
        plan_type=plan,
        quota_tier_multiplier=multiplier,
        quota_tier_multiplier_expires_at=expires_at,
    )


def test_no_override_is_exactly_the_plan_capacity() -> None:
    for plan in ("plus", "prolite", "pro", "promax", "free"):
        account = _account(plan)
        for window in ("primary", "secondary", "monthly"):
            assert capacity_for_account(account, window, NOW) == capacity_for_plan(plan, window)
    assert effective_quota_tier_multiplier(_account("pro"), NOW) == plan_quota_tier_multiplier("pro") == 20.0


def test_pro_override_scales_weekly_capacity_without_creating_primary_capacity() -> None:
    account = _account("pro", 30.0, NOW + timedelta(days=14))
    assert capacity_for_account(account, "secondary", NOW) == pytest.approx(7560.0 * 30 * 7 / 30)
    pro_weekly = capacity_for_plan("pro", "secondary")
    assert pro_weekly is not None
    assert capacity_for_account(account, "secondary", NOW) == pytest.approx(1.5 * pro_weekly)
    assert capacity_for_account(account, "primary", NOW) == 0.0


def test_override_reverts_to_plan_default_at_expiry() -> None:
    expires = NOW + timedelta(hours=1)
    account = _account("pro", 30.0, expires)
    assert effective_quota_tier_multiplier(account, expires - timedelta(seconds=1)) == 30.0
    assert effective_quota_tier_multiplier(account, expires) == 20.0
    assert capacity_for_account(account, "secondary", expires + timedelta(days=1)) == pytest.approx(
        capacity_for_plan("pro", "secondary")
    )


def test_pro_500_override_without_expiry() -> None:
    account = _account("promax", 25.0)
    assert capacity_for_account(account, "secondary", NOW) == pytest.approx(7560.0 * 25 * 7 / 30)


def test_override_never_changes_window_applicability() -> None:
    # Free has no 5 h capacity (0.0) and no monthly row for paid plans (None):
    # an override must not invent a window.
    assert capacity_for_account(_account("free", 25.0), "primary", NOW) == capacity_for_plan("free", "primary")
    assert capacity_for_account(_account("pro", 25.0), "monthly", NOW) is None
    assert capacity_for_account(_account("plus", 2.0), "primary", NOW) == 450.0


def test_timezone_aware_values_compare_in_utc() -> None:
    from datetime import timezone

    aware_expiry = (NOW + timedelta(hours=1)).replace(tzinfo=timezone.utc)
    account = _account("pro", 30.0, aware_expiry)
    assert effective_quota_tier_multiplier(account, NOW.replace(tzinfo=timezone.utc)) == 30.0
    assert effective_quota_tier_multiplier(account, NOW + timedelta(hours=2)) == 20.0


def test_non_positive_override_is_ignored() -> None:
    assert effective_quota_tier_multiplier(_account("prolite", 0.0), NOW) == 10.0


def test_raw_monthly_credits_override_is_equivalent_to_its_multiplier() -> None:
    by_credits = _account("pro")
    by_credits.quota_monthly_credits = 90_720.0
    by_multiplier = _account("pro", 12.0)
    assert effective_quota_tier_multiplier(by_credits, NOW) == pytest.approx(12.0)
    for window in ("primary", "secondary"):
        assert capacity_for_account(by_credits, window, NOW) == pytest.approx(
            capacity_for_account(by_multiplier, window, NOW)
        )
    assert capacity_for_account(by_credits, "secondary", NOW) == pytest.approx(90_720.0 * 7 / 30)


def test_raw_monthly_credits_respect_the_shared_expiry() -> None:
    from app.core.usage import effective_quota_monthly_credits

    account = _account("prolite", expires_at=NOW + timedelta(hours=1))
    account.quota_monthly_credits = 50_000.0
    assert effective_quota_monthly_credits(account, NOW) == pytest.approx(50_000.0)
    assert effective_quota_monthly_credits(account, NOW + timedelta(hours=2)) == pytest.approx(75_600.0)


def test_calibrated_capacity_after_override_expiry_requires_current_evidence() -> None:
    from app.core.usage import weekly_capacity
    from app.core.usage.allowance import ALLOWANCE_RULE_VERSION

    account = _account("plus", 1.0, NOW)
    account.calibrated_weekly_capacity_credits = 9000.0
    account.calibrated_weekly_rule_version = ALLOWANCE_RULE_VERSION
    account.calibrated_weekly_plan_type = "plus"
    account.calibrated_weekly_window_count = 1
    assert weekly_capacity(account, NOW) == (1764.0, "plan_default")
    account.calibrated_weekly_window_count = 2
    assert weekly_capacity(account, NOW - timedelta(seconds=1)) == (1764.0, "override")
    assert weekly_capacity(account, NOW) == (9000.0, "calibrated")
    assert capacity_for_account(account, "primary", NOW) == 225.0
    account.calibrated_weekly_plan_type = "pro"
    assert weekly_capacity(account, NOW) == (1764.0, "plan_default")
    account.calibrated_weekly_plan_type = "plus"
    account.calibrated_weekly_rule_version = "retired"
    assert weekly_capacity(account, NOW) == (1764.0, "plan_default")


def test_outlier_filter_counts_only_windows_supporting_the_estimate() -> None:
    from app.modules.accounts.weekly_calibration import summarize_estimates

    assert summarize_estimates([]) == (None, 0, "none")
    assert summarize_estimates([8000]) == (8000, 1, "low")
    assert summarize_estimates([499, 8000, 10000]) == (9000, 2, "medium")
    assert summarize_estimates([2000, 8000, 8000, 10000]) == (8000, 4, "high")
