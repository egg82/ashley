"""Whether nobody asked for what a proposal would do: `proposals.unasked`, null where that is unknown, as it is for
every proposal made before it was kept."""

from alembic import op

revision: str = "0172"
down_revision: str | None = "0171"


def upgrade() -> None:
    op.execute("ALTER TABLE proposals ADD COLUMN unasked boolean")


def downgrade() -> None:
    op.execute("ALTER TABLE proposals DROP COLUMN unasked")
