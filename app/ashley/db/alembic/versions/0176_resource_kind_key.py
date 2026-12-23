"""A connection may reach a calendar as well as a mailbox, and a Google account's first calendar has its mailbox's `ref`,
so a resource is one per connection, kind and ref. The key on connection and ref alone stays for one release: the code
before this one upserts on it, and no code of this release stores a calendar."""

from alembic import op

revision: str = "0176"
down_revision: str | None = "0175"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE connection_resources
            DROP CONSTRAINT connection_resources_kind_check,
            ADD CONSTRAINT connection_resources_kind_check CHECK (kind IN ('mailbox', 'calendar')),
            ADD CONSTRAINT connection_resources_kind_ref_key UNIQUE (connection_id, kind, ref)""")


def downgrade() -> None:
    op.execute("""
        DELETE FROM connection_resources WHERE kind <> 'mailbox';
        ALTER TABLE connection_resources
            DROP CONSTRAINT connection_resources_kind_ref_key,
            DROP CONSTRAINT connection_resources_kind_check,
            ADD CONSTRAINT connection_resources_kind_check CHECK (kind IN ('mailbox'))""")
