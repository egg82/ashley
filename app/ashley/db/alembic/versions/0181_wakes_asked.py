"""What an errand's check asked its person's OK for: `wakes.asked`, the held proposal's id, the tools it holds calls of and,
once given, the answer (`ashley.senses.asked`). Null on every row stored before, which reads as nothing asked. The index
is for the answer, written by the proposal's id."""

from alembic import op

revision: str = "0181"
down_revision: str | None = "0180"


def upgrade() -> None:
    op.execute("ALTER TABLE wakes ADD COLUMN asked jsonb")
    op.execute("CREATE INDEX wakes_asked ON wakes ((asked ->> 'proposal')) WHERE asked IS NOT NULL")


def downgrade() -> None:
    op.execute("DROP INDEX wakes_asked")
    op.execute("ALTER TABLE wakes DROP COLUMN asked")
