"""A screen's feed says why it is up: `live_screens.feed_cause` (the detector class that raised it, or `asked` for her tool)
and `feed_at` (when). Both are null on a row whose feed was shown before this."""

from alembic import op

revision: str = "0152"
down_revision: str | None = "0151"


def upgrade() -> None:
    op.execute("ALTER TABLE live_screens ADD COLUMN feed_cause text, ADD COLUMN feed_at timestamptz")


def downgrade() -> None:
    op.execute("ALTER TABLE live_screens DROP COLUMN feed_cause, DROP COLUMN feed_at")
