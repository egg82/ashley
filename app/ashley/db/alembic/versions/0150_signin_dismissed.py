"""An admin can say a refused sign-in is not the household's: `dismissed_at` on `signin_unmapped`."""

from alembic import op

revision: str = "0150"
down_revision: str | None = "0149"


def upgrade() -> None:
    op.execute("ALTER TABLE signin_unmapped ADD COLUMN dismissed_at timestamptz")


def downgrade() -> None:
    op.execute("ALTER TABLE signin_unmapped DROP COLUMN dismissed_at")
