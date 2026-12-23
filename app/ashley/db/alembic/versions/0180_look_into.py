"""An errand's words may wait for her next reply to its person (`wakes.route` `next_reply`), and a result is claimed by the
reply that tells it (`errands.telling_turn`, `telling_at`), so two replies at once tell it once. Downgrade sends the words
of a look still running nowhere, as `quiet`, since the version before would push them."""

from alembic import op

revision: str = "0180"
down_revision: str | None = "0179"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE wakes DROP CONSTRAINT wakes_route_check;
        ALTER TABLE wakes ADD CONSTRAINT wakes_route_check
            CHECK (route IN ('phone', 'quiet', 'room', 'screen', 'next_reply'));
        ALTER TABLE errands ADD COLUMN telling_turn bigint, ADD COLUMN telling_at timestamptz;
        """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE errands DROP COLUMN telling_turn, DROP COLUMN telling_at;
        UPDATE wakes SET route = 'quiet' WHERE route = 'next_reply';
        ALTER TABLE wakes DROP CONSTRAINT wakes_route_check;
        ALTER TABLE wakes ADD CONSTRAINT wakes_route_check CHECK (route IN ('phone', 'quiet', 'room', 'screen'));
        """)
