"""A household's monthly budget per paid provider, in USD, set by a person in the Usage room and shown less this month's
spend. Every household starts with none. Gone with its household; kept, with no setter, when the person who set it is
gone."""

from alembic import op

revision: str = "0163"
down_revision: str | None = "0162"


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE provider_budgets (
            household_id bigint NOT NULL REFERENCES households (id) ON DELETE CASCADE,
            provider text NOT NULL,
            monthly_usd numeric NOT NULL CHECK (monthly_usd > 0),
            person_id bigint REFERENCES people (id) ON DELETE SET NULL,
            set_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (household_id, provider)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE provider_budgets")
