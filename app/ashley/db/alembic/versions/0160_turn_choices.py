"""The answers her turn offers to its own question are kept with her turn (`turns.choices`, a list of labels, only
hers): code keeps them from her reply's `choices` field, never from her text."""

from alembic import op

revision: str = "0160"
down_revision: str | None = "0159"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE turns ADD COLUMN choices jsonb NOT NULL DEFAULT '[]'::jsonb,
            ADD CONSTRAINT turns_choices_hers CHECK (choices = '[]'::jsonb OR author = 'ashley')""")


def downgrade() -> None:
    op.execute("ALTER TABLE turns DROP CONSTRAINT turns_choices_hers, DROP COLUMN choices")
