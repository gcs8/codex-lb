"""Index account lookups in operational and history tables."""

import sqlalchemy as sa
from alembic import op

revision = "20261205_010000_index_account_lookups"
down_revision = "20261015_020000_scope_file_account_pins"
branch_labels = None
depends_on = None

_INDEXES = (
    ("idx_bridge_sessions_account", "http_bridge_sessions", ["account_id"]),
    ("idx_automation_runs_account", "automation_runs", ["account_id"]),
    ("idx_report_hourly_account", "request_report_hourly_rollups", ["account_id"]),
    ("idx_additional_usage_account_time", "additional_usage_history", ["account_id", sa.text("recorded_at DESC")]),
)


def upgrade() -> None:
    for name, table, columns in _INDEXES:
        op.create_index(name, table, columns, if_not_exists=True)


def downgrade() -> None:
    for name, table, _ in reversed(_INDEXES):
        op.drop_index(name, table_name=table, if_exists=True)
