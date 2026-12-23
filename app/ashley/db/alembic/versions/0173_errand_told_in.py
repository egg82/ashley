"""An errand keeps the conversation its result was told in, beside `told_at`; NULL for one told before this, or whose
conversation has since been deleted."""

from alembic import op

revision: str = "0173"
down_revision: str | None = "0172"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE errands
            ADD COLUMN told_conversation_id bigint,
            ADD CHECK (told_conversation_id IS NULL OR told_at IS NOT NULL),
            ADD FOREIGN KEY (told_conversation_id, household_id) REFERENCES conversations (id, household_id)
                ON DELETE SET NULL (told_conversation_id)""")


def downgrade() -> None:
    op.execute("ALTER TABLE errands DROP COLUMN told_conversation_id")
