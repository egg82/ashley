"""What she assumed when she set an open-ended errand: `wakes.assumed`, each vague part of the ask as the person said it
and as she took it (a JSON list, copied by each check that follows), and `wakes.assumed_confirmed_at`, when its person
confirmed them. Both null on every row stored before, which reads as nothing assumed."""

from alembic import op

revision: str = "0159"
down_revision: str | None = "0158"


def upgrade() -> None:
    op.execute("ALTER TABLE wakes ADD COLUMN assumed jsonb, ADD COLUMN assumed_confirmed_at timestamptz")


def downgrade() -> None:
    op.execute("ALTER TABLE wakes DROP COLUMN assumed, DROP COLUMN assumed_confirmed_at")
