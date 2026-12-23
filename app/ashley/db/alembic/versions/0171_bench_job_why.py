"""A bench job records where it runs and why: `machine_label` the machine's name when it was placed, `placed_by` the rule
code placed it by, `handoff_why` her own line on handing it off there, and `estimate_minutes` how long she expects it to
take. All null for a job made before, and the last two when she gave none."""

from alembic import op

revision: str = "0171"
down_revision: str | None = "0170"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE bench_jobs ADD COLUMN machine_label text, ADD COLUMN placed_by text, ADD COLUMN handoff_why text,
            ADD COLUMN estimate_minutes integer""")


def downgrade() -> None:
    op.execute("""
        ALTER TABLE bench_jobs DROP COLUMN machine_label, DROP COLUMN placed_by, DROP COLUMN handoff_why,
            DROP COLUMN estimate_minutes""")
