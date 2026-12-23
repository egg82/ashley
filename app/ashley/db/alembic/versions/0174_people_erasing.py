"""When erasing what was a removed person's alone began (`erasing_at`): from then they cannot be put back, though
`erased_at` is set only when it has finished. Nothing sets it yet."""

from alembic import op

revision: str = "0174"
down_revision: str | None = "0173"


def upgrade() -> None:
    op.execute("ALTER TABLE people ADD COLUMN erasing_at timestamptz, "
               "ADD CONSTRAINT people_erasing_is_removed CHECK (erasing_at IS NULL OR removed_at IS NOT NULL)")


def downgrade() -> None:
    op.execute("ALTER TABLE people DROP COLUMN erasing_at")
