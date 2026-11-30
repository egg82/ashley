"""A Claude Code bench job names the machine it runs on: `machine_id`, the id of the person's herdr connection chosen at
hand-off. NULL is the person's default machine, as every job before this ran. No foreign key: a job whose machine
was removed must not move to another one, so a dangling id finds no bridge and the job ends `not_connected`."""

from alembic import op

revision: str = "0157"
down_revision: str | None = "0156"


def upgrade() -> None:
    op.execute("ALTER TABLE bench_jobs ADD COLUMN machine_id bigint")


def downgrade() -> None:
    op.execute("ALTER TABLE bench_jobs DROP COLUMN machine_id")
