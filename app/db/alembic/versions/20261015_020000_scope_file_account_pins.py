"""Associate file registration with its API key."""

import sqlalchemy as sa
from alembic import op

revision = "20261015_020000_scope_file_account_pins"
down_revision = "20261015_010000_add_reset_credit_key_permission"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("file_account_pins", sa.Column("api_key_id", sa.String(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("file_account_pins") as batch:
        batch.drop_column("api_key_id")
