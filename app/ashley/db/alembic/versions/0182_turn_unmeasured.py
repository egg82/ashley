"""The figures she stated that nothing measured are kept with her turn (`turns.unmeasured`, a list of them as she wrote
them, only hers): code keeps them from her reply's `unmeasured` field, never from her text. Empty on every row stored
before."""

from alembic import op

revision: str = "0182"
down_revision: str | None = "0181"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE turns ADD COLUMN unmeasured jsonb NOT NULL DEFAULT '[]'::jsonb,
            ADD CONSTRAINT turns_unmeasured_hers CHECK (unmeasured = '[]'::jsonb OR author = 'ashley')""")


def downgrade() -> None:
    op.execute("ALTER TABLE turns DROP CONSTRAINT turns_unmeasured_hers, DROP COLUMN unmeasured")
