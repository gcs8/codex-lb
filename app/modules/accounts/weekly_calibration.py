"""Measure recurring weekly subscription capacity from retained account history."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise
from statistics import median

from sqlalchemy import and_, case, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.plan_types import canonicalize_account_plan_type
from app.core.usage import DEFAULT_WINDOW_MINUTES_SECONDARY
from app.core.usage.allowance import ALLOWANCE_RULE_VERSION
from app.core.usage.logs import SUCCESS_STATUS
from app.core.utils.time import naive_utc_to_epoch, to_utc_naive, utcnow
from app.db.models import Account, DashboardSettings, RequestLog, UsageHistory
from app.db.session import sqlite_writer_section
from app.modules.accounts.usage_time_rollup import WARMUP_REQUEST_KINDS
from app.modules.proxy.account_cache import get_account_selection_cache, propagate_account_routing_change

_MAX_WINDOWS = 12
# Bound memory even if a collector repeatedly wrote duplicate samples.
_MAX_SAMPLES = 125_000


@dataclass(frozen=True, slots=True)
class Observation:
    at: datetime
    reset: int
    percent: float
    slot: str


@dataclass(frozen=True, slots=True)
class Stretch:
    start: datetime
    end: datetime
    delta: float


def _weekly_stretches(samples: Sequence[Observation]) -> list[Stretch]:
    # Sort by reset so a legacy primary-slot weekly stream can coexist with
    # secondary observations. One upstream reset contributes at most one vote.
    groups: list[list[Observation]] = []
    for sample in sorted(samples, key=lambda row: row.reset):
        if not groups or sample.reset - groups[-1][0].reset > 5:
            groups.append([])
        groups[-1].append(sample)

    stretches = []
    for group in reversed(groups):
        # Prefer the canonical secondary stream when both slots exist.
        slot = "secondary" if any(row.slot == "secondary" for row in group) else group[0].slot
        rows = sorted((row for row in group if row.slot == slot), key=lambda row: row.at)
        # A decrease at the same reset may represent a redeemed reset credit.
        # Exclude that window. Stop before exhaustion, where logs can include
        # charges to a purchased balance indistinguishable from allowance.
        if any(b.percent < a.percent for a, b in pairwise(rows)):
            continue
        usable = [row for row in rows if 0 <= row.percent < 100 and naive_utc_to_epoch(row.at) < row.reset]
        if not usable:
            continue
        first, last = usable[0], usable[-1]
        delta = last.percent - first.percent
        if first.at < last.at and delta >= 8:
            stretches.append(Stretch(first.at, last.at, delta))
            if len(stretches) == _MAX_WINDOWS:
                break
    return stretches


def summarize_estimates(estimates: list[float]) -> tuple[float | None, int, str]:
    if not estimates:
        return None, 0, "none"
    floor = median(estimates) * 0.25
    surviving = [value for value in estimates if value >= floor]
    count = len(surviving)
    return median(surviving), count, "high" if count >= 4 else "medium" if count >= 2 else "low"


async def _has_purchased_usage(session: AsyncSession, account_id: str, stretch: Stretch) -> bool:
    # Credit balances are sometimes reported on the short window only. An
    # observed debit or exhausted window with available purchased credits
    # makes the request allowance sum ambiguous for the whole stretch.
    history = UsageHistory
    observations = (
        select(
            history.credits_balance.label("balance"),
            func.lag(history.credits_balance).over(order_by=(history.recorded_at, history.id)).label("previous"),
            and_(
                history.used_percent >= 100,
                or_(history.credits_has.is_(True), history.credits_unlimited.is_(True), history.credits_balance > 0),
            ).label("overflow"),
        )
        .where(
            history.account_id == account_id,
            history.recorded_at.between(stretch.start, stretch.end),
            or_(
                history.credits_balance.is_not(None), history.credits_has.is_(True), history.credits_unlimited.is_(True)
            ),
        )
        .subquery()
    )
    ambiguous = (
        select(observations.c.balance)
        .where(or_(observations.c.overflow, observations.c.balance < observations.c.previous))
        .exists()
    )
    return bool(await session.scalar(select(ambiguous)))


async def recalibrate_capacity(session: AsyncSession, account_id: str) -> bool:
    now = utcnow()
    account_row = (
        await session.execute(
            select(Account.plan_type, Account.plan_changed_at).where(
                Account.id == account_id,
                Account.delete_requested_at.is_(None),
            )
        )
    ).one_or_none()
    if account_row is None:
        return False
    account_plan, plan_changed_at = account_row
    canonical_plan = canonicalize_account_plan_type(account_plan)
    retention_days = await session.scalar(select(DashboardSettings.request_log_retention_days).limit(1))
    since = max(datetime.fromisoformat(ALLOWANCE_RULE_VERSION), now - timedelta(weeks=_MAX_WINDOWS))
    if plan_changed_at is not None:
        since = max(since, to_utc_naive(plan_changed_at))
    retention_cutoff = now - timedelta(days=retention_days) if retention_days and retention_days > 0 else None
    history = UsageHistory
    result = await session.execute(
        select(history.recorded_at, history.reset_at, history.used_percent, history.window)
        .where(
            history.account_id == account_id,
            history.recorded_at.between(since, now),
            history.reset_at.is_not(None),
            or_(
                and_(
                    history.window == "secondary",
                    or_(history.window_minutes == DEFAULT_WINDOW_MINUTES_SECONDARY, history.window_minutes.is_(None)),
                ),
                and_(
                    or_(history.window == "primary", history.window.is_(None)),
                    history.window_minutes == DEFAULT_WINDOW_MINUTES_SECONDARY,
                ),
            ),
        )
        .order_by(history.recorded_at.desc(), history.id.desc())
        .limit(_MAX_SAMPLES)
    )
    samples = [
        Observation(at, reset, percent, slot or "primary") for at, reset, percent, slot in result if reset is not None
    ]
    log = RequestLog
    tokens = func.coalesce(log.input_tokens, 0) + func.coalesce(log.output_tokens, log.reasoning_tokens, 0)
    estimates = []
    for stretch in _weekly_stretches(samples):
        # Skip stretches whose start precedes or straddles the request-log
        # retention frontier; pruned request logs would undercount credits.
        if retention_cutoff is not None and stretch.start <= retention_cutoff:
            continue
        credits, total, unknown, stale = (
            await session.execute(
                select(
                    func.sum(log.allowance_credits),
                    func.sum(tokens),
                    func.sum(case((log.allowance_credits.is_(None), tokens), else_=0)),
                    func.count().filter(log.allowance_rule_version.is_distinct_from(ALLOWANCE_RULE_VERSION)),
                ).where(
                    log.account_id == account_id,
                    log.requested_at.between(stretch.start, stretch.end),
                    log.deleted_at.is_(None),
                    log.request_kind.not_in(WARMUP_REQUEST_KINDS),
                    log.model_source_id.is_(None),
                    or_(log.model_source_kind.is_(None), log.model_source_kind == "subscription"),
                    log.status == SUCCESS_STATUS,
                )
            )
        ).one()
        if stale or not credits or credits <= 0 or unknown > total * 0.05:
            continue
        if not await _has_purchased_usage(session, account_id, stretch):
            estimates.append(100.0 * credits / stretch.delta)
    capacity, count, confidence = summarize_estimates(estimates)
    # Release the read snapshot before acquiring the SQLite writer lock.
    await session.commit()
    plan_changed_clause = (
        Account.plan_changed_at.is_(None) if plan_changed_at is None else Account.plan_changed_at == plan_changed_at
    )
    async with sqlite_writer_section():
        # An older concurrent scan or a scan from before a plan change must not
        # overwrite a newer observation or re-attach stale-plan capacity.
        saved = await session.scalar(
            update(Account)
            .where(
                Account.id == account_id,
                Account.delete_requested_at.is_(None),
                Account.plan_type == account_plan,
                plan_changed_clause,
                or_(Account.calibrated_weekly_updated_at.is_(None), Account.calibrated_weekly_updated_at <= now),
            )
            .values(
                calibrated_weekly_capacity_credits=capacity,
                calibrated_weekly_window_count=count,
                calibrated_weekly_confidence=confidence,
                calibrated_weekly_rule_version=ALLOWANCE_RULE_VERSION,
                calibrated_weekly_plan_type=canonical_plan,
                calibrated_weekly_updated_at=now,
            )
            .returning(Account.id)
        )
        await session.commit()
    if saved is None:
        return (
            await session.scalar(
                select(Account.id).where(Account.id == account_id, Account.delete_requested_at.is_(None))
            )
            is not None
        )
    get_account_selection_cache().invalidate()
    await propagate_account_routing_change()
    return True
