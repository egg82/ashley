"""When a person was removed from their household (`removed_at`, NULL while they are of it), by whom, and when what was
theirs alone was erased (`erased_at`). Nothing sets them yet. The row stays, so what they said keeps a name."""

from alembic import op

revision: str = "0170"
down_revision: str | None = "0169"


def upgrade() -> None:
    op.execute("ALTER TABLE people ADD COLUMN removed_at timestamptz, "
               "ADD COLUMN removed_by bigint REFERENCES people (id) ON DELETE SET NULL, "
               "ADD COLUMN erased_at timestamptz")


def downgrade() -> None:
    op.execute("ALTER TABLE people DROP COLUMN erased_at, DROP COLUMN removed_by, DROP COLUMN removed_at")
