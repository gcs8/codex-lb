"""Store per-account weekly calibration and identify the request allowance rule."""

import sqlalchemy as sa
from alembic import op

revision = "20261206_010000_add_calibrated_weekly_capacity"
down_revision = "20261206_000000_add_allowance_credits"
branch_labels = None
depends_on = None

_ACCOUNT_COLUMNS = (
    ("calibrated_weekly_capacity_credits", sa.Float()),
    ("calibrated_weekly_window_count", sa.Integer()),
    ("calibrated_weekly_confidence", sa.String()),
    ("calibrated_weekly_rule_version", sa.String()),
    ("calibrated_weekly_plan_type", sa.String()),
    ("calibrated_weekly_updated_at", sa.DateTime()),
    ("plan_changed_at", sa.DateTime()),
)


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    existing = {column["name"] for column in inspector.get_columns("accounts")}
    for name, column_type in _ACCOUNT_COLUMNS:
        if name not in existing:
            op.add_column("accounts", sa.Column(name, column_type, nullable=True))
    # All existing allowance values were priced by #101. A constant default
    # also labels writes by older replicas without rewriting retained logs.
    if "allowance_rule_version" not in {column["name"] for column in inspector.get_columns("request_logs")}:
        op.add_column("request_logs", sa.Column("allowance_rule_version", sa.String(), server_default="2026-10-11"))


def downgrade() -> None:
    op.drop_column("request_logs", "allowance_rule_version")
    for name, _ in reversed(_ACCOUNT_COLUMNS):
        op.drop_column("accounts", name)
