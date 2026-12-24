"""Which chat's bench view a screen shows (`live_screens.bench_chat`), as the page last reported it; null for none, and
for a page from before the report carried it."""

from alembic import op

revision: str = "0184"
down_revision: str | None = "0183"


def upgrade() -> None:
    op.execute("ALTER TABLE live_screens ADD COLUMN bench_chat bigint")


def downgrade() -> None:
    op.execute("ALTER TABLE live_screens DROP COLUMN bench_chat")
