"""Backfill subscription credits from retained requests at each rollup's grain."""

import sqlalchemy as sa
from alembic import op

from app.core.usage.allowance import subscription_allowance_credits
from app.core.usage.pricing import UsageTokens
from app.db.models import (
    AccountUsageRollup,
    AccountUsageRollupState,
    ApiKeyUsageRollup,
    RequestDemandQuarterRollup,
    RequestLog,
    RequestReportHourlyRollup,
    RequestUsageHourlyRollup,
)
from app.modules.accounts.usage_time_rollup import _dimension_expr, conversation_id_expr, request_epoch_bucket
from app.modules.reports.filters import _normal_traffic_clause

revision = "20261206_000000_add_allowance_credits"
down_revision = "20261205_010000_index_account_lookups"
branch_labels = None
depends_on = None

_ROLLUPS = (
    AccountUsageRollup,
    ApiKeyUsageRollup,
    RequestUsageHourlyRollup,
    RequestDemandQuarterRollup,
    RequestReportHourlyRollup,
)


def _price_page(bind, ids):
    log = RequestLog
    state_table = AccountUsageRollupState
    if bind.dialect.name == "sqlite":
        # Acquire SQLite's writer lock before reading the fold snapshot.
        bind.execute(sa.update(state_table).where(state_table.id == 1).values(id=1))
    state = bind.execute(
        sa.select(state_table.folded_through, state_table.hourly_folded_through, state_table.reports_folded_through)
        .where(state_table.id == 1)
        .with_for_update()
    ).first()
    rows = bind.execute(
        sa.select(
            log.id,
            log.model,
            log.requested_at,
            log.service_tier,
            log.input_tokens,
            log.cached_input_tokens,
            sa.func.coalesce(log.output_tokens, log.reasoning_tokens).label("output"),
        )
        .where(
            log.id.in_(ids),
            log.allowance_credits.is_(None),
            log.model_source_id.is_(None),
            sa.or_(log.model_source_kind.is_(None), log.model_source_kind == "subscription"),
            log.input_tokens.is_not(None),
            sa.or_(log.output_tokens.is_not(None), log.reasoning_tokens.is_not(None)),
        )
        .with_for_update()
    )
    prices = []
    for row in rows:
        usage = UsageTokens(row.input_tokens, row.output, row.cached_input_tokens or 0)
        credits = subscription_allowance_credits(row.model, usage, row.service_tier, row.requested_at)
        if credits is not None:
            prices.append((row.id, credits))
    if not prices:
        return
    page = sa.values(sa.column("id", sa.Integer), sa.column("credits", sa.Float)).data(prices).cte("priced")
    bind.execute(sa.update(log).where(log.id == page.c.id).values(allowance_credits=page.c.credits))
    if state is None:
        return
    priced = log.id.in_([row_id for row_id, _ in prices])
    normal = log.request_kind.not_in(("warmup", "limit_warmup"))
    lifetime = (priced, normal, log.requested_at <= state.folded_through)
    # A duplicate outside this page can supersede an account request.
    newer = log.__table__.alias("newer")
    superseded = sa.exists().where(
        newer.c.account_id == log.account_id,
        newer.c.request_id == log.request_id,
        newer.c.requested_at == log.requested_at,
        newer.c.id > log.id,
        newer.c.deleted_at.is_(None),
        newer.c.request_kind.not_in(("warmup", "limit_warmup")),
    )
    _add_folded(bind, AccountUsageRollup, [log.account_id], *lifetime, log.deleted_at.is_(None), ~superseded)
    _add_folded(bind, ApiKeyUsageRollup, [log.api_key_id], *lifetime)
    _time_rollups(bind, state, priced)


def _add_folded(bind, model, keys, *conditions):
    sums = (
        sa.select(*keys, sa.func.sum(RequestLog.allowance_credits).label("credits"))
        .where(*conditions)
        .group_by(*keys)
        .subquery()
    )
    bind.execute(
        sa.update(model)
        .where(*(getattr(model, key.name) == sums.c[key.name] for key in keys))
        .values(allowance_credits=model.allowance_credits + sums.c.credits)
    )


def _time_rollups(bind, state, priced):
    log = RequestLog
    account = _dimension_expr(log.account_id).label("account_id")
    key = _dimension_expr(log.api_key_id).label("api_key_id")
    deleted = log.deleted_at.is_not(None).label("is_deleted")
    hour = request_epoch_bucket(bind.dialect.name, 3600).label("bucket_epoch")
    quarter = request_epoch_bucket(bind.dialect.name, 900).label("slot_epoch")
    dimensions = (
        (
            RequestUsageHourlyRollup,
            state.hourly_folded_through,
            [
                hour,
                account,
                key,
                log.model,
                _dimension_expr(log.service_tier).label("service_tier"),
                log.request_kind,
                deleted,
            ],
        ),
        (
            RequestDemandQuarterRollup,
            state.hourly_folded_through,
            [
                quarter,
                account,
                key,
                log.model,
                _dimension_expr(log.reasoning_effort).label("reasoning_effort"),
                log.request_kind,
                log.status,
                deleted,
            ],
        ),
        (
            RequestReportHourlyRollup,
            state.reports_folded_through,
            [
                hour,
                account,
                key,
                log.model,
                _dimension_expr(log.useragent_group).label("useragent_group"),
                _dimension_expr(conversation_id_expr()).label("conversation_id"),
            ],
        ),
    )
    for model, watermark, keys in dimensions:
        filters = [_normal_traffic_clause()] if model is RequestReportHourlyRollup else []
        _add_folded(bind, model, keys, priced, log.requested_at < watermark, *filters)


def upgrade() -> None:
    bind = op.get_bind()
    for model in (RequestLog, *_ROLLUPS):
        name = model.__tablename__
        if "allowance_credits" not in {c["name"] for c in sa.inspect(bind).get_columns(name)}:
            raw = model is RequestLog
            op.add_column(
                name,
                sa.Column("allowance_credits", sa.Float(), nullable=raw, server_default=None if raw else sa.text("0")),
            )
    # Commit DDL before pricing, then commit each page's raw and folded
    # deltas together. A restart skips already-priced rows. A finite ceiling
    # prevents inserts from extending the migration indefinitely.
    with op.get_context().autocommit_block():
        ceiling = bind.scalar(sa.select(sa.func.max(RequestLog.id)))
    last_id = 0
    while ceiling is not None and last_id < ceiling:
        with op.get_context().autocommit_block():
            ids = bind.scalars(
                sa.select(RequestLog.id)
                .where(RequestLog.id > last_id, RequestLog.id <= ceiling, RequestLog.allowance_credits.is_(None))
                .order_by(RequestLog.id)
                .limit(400)
            ).all()
        if not ids:
            break
        _price_page(bind, ids)
        last_id = ids[-1]


def downgrade() -> None:
    for model in (*_ROLLUPS, RequestLog):
        op.drop_column(model.__tablename__, "allowance_credits")
