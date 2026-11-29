"""A bench carries an ordered list of kinds of work: `benches.work` is a text array, a bench's one kind becoming a list of
one and a bench with none an empty list."""

from alembic import op

revision: str = "0155"
down_revision: str | None = "0154"


def upgrade() -> None:
    op.execute("ALTER TABLE benches DROP CONSTRAINT benches_work_check")
    op.execute("ALTER TABLE benches ALTER COLUMN work TYPE text[] "
               "USING CASE WHEN work IS NULL THEN '{}'::text[] ELSE ARRAY[work] END")
    op.execute("ALTER TABLE benches ALTER COLUMN work SET DEFAULT '{}', ALTER COLUMN work SET NOT NULL")


def downgrade() -> None:
    op.execute("ALTER TABLE benches ALTER COLUMN work DROP NOT NULL, ALTER COLUMN work DROP DEFAULT")
    op.execute("ALTER TABLE benches ALTER COLUMN work TYPE text USING work[1]")
    op.execute(r"ALTER TABLE benches ADD CONSTRAINT benches_work_check CHECK (work ~ '\S')")
