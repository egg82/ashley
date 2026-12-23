"""A mailbox and a calendar of one connection may have the same `ref`: the key on connection and ref alone goes. The
release before this one upserts on connection, kind and ref, so its pods run beside this schema."""

from alembic import op

revision: str = "0177"
down_revision: str | None = "0176"


def upgrade() -> None:
    op.execute("ALTER TABLE connection_resources DROP CONSTRAINT connection_resources_connection_id_ref_key")


def downgrade() -> None:
    op.execute("""
        DELETE FROM connection_resources WHERE kind <> 'mailbox';
        ALTER TABLE connection_resources
            ADD CONSTRAINT connection_resources_connection_id_ref_key UNIQUE (connection_id, ref)""")
