"""A screen piece a person holds (`held`): her moves and removals leave its order and size alone
(`ashley.workshop.model.Place`)."""

from alembic import op

revision: str = "0151"
down_revision: str | None = "0150"


def upgrade() -> None:
    op.execute("ALTER TABLE bench_pieces ADD COLUMN held boolean NOT NULL DEFAULT false")


def downgrade() -> None:
    op.execute("ALTER TABLE bench_pieces DROP COLUMN held")
