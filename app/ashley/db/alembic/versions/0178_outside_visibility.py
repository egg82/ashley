"""The outside record keeps the connection a change went through and who may see it (`ashley.senses.outside_record`):
`outside_actions` gains `connection_id` and `visibility` (`shared` or `private`). Rows kept before, and rows a pod of
the version before inserts, are `private` with no connection."""

from alembic import op

revision: str = "0178"
down_revision: str | None = "0177"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE outside_actions
            ADD COLUMN connection_id bigint,
            ADD COLUMN visibility text NOT NULL DEFAULT 'private' CHECK (visibility IN ('shared', 'private'))""")


def downgrade() -> None:
    op.execute("ALTER TABLE outside_actions DROP COLUMN visibility, DROP COLUMN connection_id")
