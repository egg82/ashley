"""The voice a household chose to hear her in, set by a person in Settings: one provider's voice id and the name it was
chosen by. Every household starts with none, which is the shipped voice. Gone with its household; kept, with no setter,
when the person who set it is gone."""

from alembic import op

revision: str = "0165"
down_revision: str | None = "0164"


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE household_voices (
            household_id bigint PRIMARY KEY REFERENCES households (id) ON DELETE CASCADE,
            provider text NOT NULL,
            voice_id text NOT NULL,
            name text NOT NULL,
            person_id bigint REFERENCES people (id) ON DELETE SET NULL,
            set_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE household_voices")
