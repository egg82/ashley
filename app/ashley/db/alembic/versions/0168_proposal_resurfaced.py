"""A proposal that lapsed unanswered is raised again once: `proposals.resurfaced_at`, when it was, null until then.
Those already lapsed go: a no to them was not recorded, so they cannot be told from the unanswered."""

from alembic import op

revision: str = "0168"
down_revision: str | None = "0167"


def upgrade() -> None:
    op.execute("DELETE FROM proposals WHERE created_at < now() - interval '1 day'")
    op.execute("ALTER TABLE proposals ADD COLUMN resurfaced_at timestamptz")


def downgrade() -> None:
    op.execute("ALTER TABLE proposals DROP COLUMN resurfaced_at")
