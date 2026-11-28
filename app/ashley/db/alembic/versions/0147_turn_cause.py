"""A turn of the household keeps the record that started it."""

from alembic import op

revision: str = "0147"
down_revision: str | None = "0146"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE turns ADD COLUMN cause_kind text, ADD COLUMN cause_id bigint,
            ADD CONSTRAINT turns_cause_both CHECK ((cause_kind IS NULL) = (cause_id IS NULL)),
            ADD CONSTRAINT turns_cause_household CHECK (cause_kind IS NULL OR author = 'household')""")


def downgrade() -> None:
    op.execute("ALTER TABLE turns DROP CONSTRAINT turns_cause_household, DROP CONSTRAINT turns_cause_both, "
               "DROP COLUMN cause_id, DROP COLUMN cause_kind")
