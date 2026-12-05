"""backfill request log useragent families

Revision ID: 20260722_000000_backfill_request_log_useragent_families
Revises: 20260720_000000_add_request_log_conversation_id
Create Date: 2026-07-22 00:00:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260722_000000_backfill_request_log_useragent_families"
down_revision = "20260720_000000_add_request_log_conversation_id"
branch_labels = None
depends_on = None


_BATCH_SIZE = 1000


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        slash = "position('/' in useragent)"
        family = f"substring(useragent from 1 for {slash} - 1)"
        differs = f"useragent_group IS DISTINCT FROM {family}"
    else:
        slash = "instr(useragent, '/')"
        family = f"substr(useragent, 1, {slash} - 1)"
        differs = f"useragent_group IS NOT {family}"

    # Each UPDATE commits independently. A retry resumes from remaining rows
    # whose stored group is missing or differs from the exact prefix before '/'.
    after = ""
    last_id: int | None = None
    with op.get_context().autocommit_block():
        while True:
            updated = (
                bind.execute(
                    sa.text(
                        f"UPDATE request_logs SET useragent_group = {family} "
                        f"WHERE {differs} AND id IN ("
                        "SELECT id FROM request_logs "
                        f"WHERE useragent IS NOT NULL AND {slash} > 0 AND {differs} "
                        f"{after} ORDER BY id LIMIT :batch_size) RETURNING id"
                    ),
                    {"batch_size": _BATCH_SIZE, "last_id": last_id},
                )
                .scalars()
                .all()
            )
            if not updated:
                break
            last_id = max(updated)
            after = "AND id > :last_id"


def downgrade() -> None:
    pass
