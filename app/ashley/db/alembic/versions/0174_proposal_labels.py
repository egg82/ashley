"""The names a proposal gives its buttons: `proposals.yes_label` and `no_label`, null for the usual words."""

from alembic import op

revision: str = "0174"
down_revision: str | None = "0173"


def upgrade() -> None:
    op.execute("ALTER TABLE proposals ADD COLUMN yes_label text, ADD COLUMN no_label text")


def downgrade() -> None:
    op.execute("ALTER TABLE proposals DROP COLUMN yes_label, DROP COLUMN no_label")
