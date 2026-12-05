"""Associate file registration with its API key."""

import sqlalchemy as sa
from alembic import op

revision = "20261015_020000_scope_file_account_pins"
down_revision = "20261015_010000_add_reset_credit_key_permission"
branch_labels = None
depends_on = None

_TABLE = "file_account_pins"
_COLUMN = "api_key_id"


def _columns() -> set[str] | None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table(_TABLE):
        return None
    return {str(column["name"]) for column in inspector.get_columns(_TABLE)}


def upgrade() -> None:
    columns = _columns()
    if columns is None or _COLUMN in columns:
        return
    op.add_column(_TABLE, sa.Column(_COLUMN, sa.String(), nullable=True))


def downgrade() -> None:
    columns = _columns()
    if not columns or _COLUMN not in columns:
        return
    with op.batch_alter_table(_TABLE) as batch_op:
        batch_op.drop_column(_COLUMN)
