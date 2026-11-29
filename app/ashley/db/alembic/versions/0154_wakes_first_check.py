"""An errand's identity across its checks: `wakes.first_check`, the id of the check it began with (its own id for the
first). A plain integer, not a key, so pruning an old check does not erase the errand. Backfilled by walking `follows`."""

from alembic import op

revision: str = "0154"
down_revision: str | None = "0153"


def upgrade() -> None:
    op.execute("ALTER TABLE wakes ADD COLUMN first_check bigint")
    op.execute("""
        WITH RECURSIVE chain (id, first_check) AS (
            SELECT id, id FROM wakes WHERE kind = 'reminder' AND follows IS NULL
            UNION ALL
            SELECT w.id, c.first_check FROM wakes w JOIN chain c ON w.follows = c.id
        )
        UPDATE wakes SET first_check = chain.first_check FROM chain WHERE wakes.id = chain.id""")


def downgrade() -> None:
    op.execute("ALTER TABLE wakes DROP COLUMN first_check")
