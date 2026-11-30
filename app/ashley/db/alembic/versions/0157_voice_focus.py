"""`voice_focus`: the bench each person is working at by voice, one row per person, renewed by each voice turn there.
It goes with its bench or its person."""

from alembic import op

revision: str = "0157"
down_revision: str | None = "0156"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE voice_focus (
            household_id bigint NOT NULL,
            person_id bigint NOT NULL,
            bench_id bigint NOT NULL,
            renewed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (household_id, person_id),
            FOREIGN KEY (person_id, household_id) REFERENCES people (id, household_id) ON DELETE CASCADE,
            FOREIGN KEY (bench_id, household_id) REFERENCES benches (id, household_id) ON DELETE CASCADE
        );
    """)


def downgrade() -> None:
    op.execute("DROP TABLE voice_focus")
