"""Index account lookups in operational and history tables."""

from contextlib import nullcontext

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
    bind = op.get_bind()
    postgres = bind.dialect.name == "postgresql"
    with op.get_context().autocommit_block() if postgres else nullcontext():
        for name, table, columns in _INDEXES:
            if postgres:
                # An interrupted concurrent build can leave an invalid index of the same name.
                invalid = bind.scalar(
                    sa.text("SELECT NOT indisvalid FROM pg_index WHERE indexrelid = to_regclass(:name)"),
                    {"name": name},
                )
                if invalid:
                    op.drop_index(name, table_name=table, if_exists=True, postgresql_concurrently=True)
            op.create_index(name, table, columns, if_not_exists=True, postgresql_concurrently=postgres)


def downgrade() -> None:
    postgres = op.get_bind().dialect.name == "postgresql"
    with op.get_context().autocommit_block() if postgres else nullcontext():
        for name, table, _ in reversed(_INDEXES):
            op.drop_index(name, table_name=table, if_exists=True, postgresql_concurrently=postgres)
