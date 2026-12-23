"""What a code run was for (`code_runs.purpose`): `design`, the run that makes the piece, or the name of a simulation's
profile. Rows kept before, and rows a pod of the version before inserts, are `design`. Downgrade deletes the others, which
the version before would read as the piece's own runs."""

from alembic import op

revision: str = "0179"
down_revision: str | None = "0178"


def upgrade() -> None:
    op.execute("ALTER TABLE code_runs ADD COLUMN purpose text NOT NULL DEFAULT 'design' CHECK (purpose <> '')")


def downgrade() -> None:
    op.execute("DELETE FROM code_runs WHERE purpose <> 'design'")
    op.execute("ALTER TABLE code_runs DROP COLUMN purpose")
