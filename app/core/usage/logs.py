from __future__ import annotations

from typing import Protocol

from app.core.usage.pricing import (
    UsageCostBreakdown,
    UsageTokens,
    calculate_cost_breakdown_from_usage,
    calculate_cost_from_usage,
    get_pricing_for_model,
)

# Request-log status classification shared by every error-metric surface
# (usage builders, time rollups, reports, fleet): `cancelled` is a normal
# client-side terminal (written when the downstream client disconnects before
# the final event lands — routing health already treats it as non-penalizing),
# so only statuses outside this tuple count as errors.
SUCCESS_STATUS = "success"
CANCELLED_STATUS = "cancelled"
CONTROLLED_INTERRUPTION_ERROR_CODE = "interrupted"
NON_ERROR_STATUSES: tuple[str, ...] = (SUCCESS_STATUS, CANCELLED_STATUS)
# The error code cancelled rows carry; excluded read-side from historical
# error-satellite rollup rows that were folded under the legacy
# `status != 'success'` filter.
CLIENT_DISCONNECT_ERROR_CODE = "client_disconnected"


class RequestLogLike(Protocol):
    @property
    def model(self) -> str | None: ...

    @property
    def service_tier(self) -> str | None: ...

    @property
    def input_tokens(self) -> int | None: ...

    @property
    def output_tokens(self) -> int | None: ...

    @property
    def cached_input_tokens(self) -> int | None: ...

    @property
    def reasoning_tokens(self) -> int | None: ...

    @property
    def cost_usd(self) -> float | None: ...


def cached_input_tokens_from_log(log: RequestLogLike) -> int | None:
    cached_tokens = log.cached_input_tokens
    if cached_tokens is None:
        return None
    cached_tokens = max(0, int(cached_tokens))
    input_tokens = log.input_tokens
    if input_tokens is not None:
        cached_tokens = min(cached_tokens, int(input_tokens))
    return cached_tokens


def usage_tokens_from_log(log: RequestLogLike) -> UsageTokens | None:
    input_tokens = log.input_tokens
    if input_tokens is None:
        return None
    output_tokens = output_tokens_from_log(log)
    if output_tokens is None:
        return None
    cached_tokens = cached_input_tokens_from_log(log) or 0
    return UsageTokens(
        input_tokens=float(input_tokens),
        output_tokens=float(output_tokens),
        cached_input_tokens=float(cached_tokens),
    )


def output_tokens_from_log(log: RequestLogLike) -> int | None:
    output_tokens = log.output_tokens
    if output_tokens is not None:
        return int(output_tokens)
    reasoning_tokens = log.reasoning_tokens
    if reasoning_tokens is None:
        return None
    return int(reasoning_tokens)


def calculated_cost_from_log(log: RequestLogLike, *, precision: int | None = None) -> float | None:
    if not log.model:
        return None
    usage = usage_tokens_from_log(log)
    if not usage:
        return None
    resolved = get_pricing_for_model(log.model, None, None)
    if not resolved:
        return None
    _, price = resolved
    cost = calculate_cost_from_usage(usage, price, service_tier=log.service_tier)
    if cost is None:
        return None
    if precision is None:
        return cost
    return round(cost, precision)


def cost_from_log(log: RequestLogLike, *, precision: int | None = None) -> float | None:
    cost = log.cost_usd
    if cost is None:
        return None
    if precision is None:
        return float(cost)
    return round(float(cost), precision)


def _totals_match(left: float | None, right: float | None, *, precision: int | None) -> bool:
    if left is None or right is None:
        return False
    if precision is None:
        return left == right
    return abs(left - right) < (10 ** (-precision)) / 2


def cost_breakdown_from_log(log: RequestLogLike, *, precision: int | None = None) -> UsageCostBreakdown:
    persisted = cost_from_log(log)
    resolved = get_pricing_for_model(log.model, None, None) if log.model else None
    input_tokens = log.input_tokens
    cached_tokens = cached_input_tokens_from_log(log)
    output_tokens = output_tokens_from_log(log)
    raw = None
    if resolved and (input_tokens is not None or output_tokens is not None):
        raw = calculate_cost_breakdown_from_usage(
            UsageTokens(float(input_tokens or 0), float(output_tokens or 0), float(cached_tokens or 0)),
            resolved[1],
            service_tier=log.service_tier,
        )
    complete = input_tokens is not None and output_tokens is not None
    raw_total = raw.total_usd if raw and complete else None

    def rounded(value: float | None) -> float | None:
        return round(value, precision) if value is not None and precision is not None else value

    if raw is None or (persisted is not None and not _totals_match(persisted, raw_total, precision=precision)):
        return UsageCostBreakdown(None, None, None, rounded(persisted))
    input_usd = rounded(raw.input_usd)
    cached_usd = rounded(raw.cached_input_usd)
    output_usd = rounded(raw.output_usd)
    total = rounded(persisted)
    if persisted is None and complete and input_usd is not None and cached_usd is not None and output_usd is not None:
        total = rounded(input_usd + cached_usd + output_usd)
    return UsageCostBreakdown(
        input_usd if input_tokens is not None and cached_tokens is not None else None,
        cached_usd if input_tokens is not None and cached_tokens is not None else None,
        output_usd if output_tokens is not None else None,
        total,
    )


def total_tokens_from_log(log: RequestLogLike) -> int | None:
    input_tokens = log.input_tokens
    output_tokens = output_tokens_from_log(log)
    if input_tokens is None and output_tokens is None:
        return None
    return (input_tokens or 0) + (output_tokens or 0)
