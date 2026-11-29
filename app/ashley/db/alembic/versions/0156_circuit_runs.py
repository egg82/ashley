"""A code run's language may be `circuit` too: the constraint on `code_runs.language` names all three. Downgrade deletes
the circuit runs, which the older constraint refuses."""

from alembic import op

revision: str = "0156"
down_revision: str | None = "0155"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE code_runs DROP CONSTRAINT code_runs_language_check;
        ALTER TABLE code_runs ADD CONSTRAINT code_runs_language_check
            CHECK (language IN ('python', 'build123d', 'circuit'));
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM code_runs WHERE language = 'circuit';
        ALTER TABLE code_runs DROP CONSTRAINT code_runs_language_check;
        ALTER TABLE code_runs ADD CONSTRAINT code_runs_language_check CHECK (language IN ('python', 'build123d'));
    """)
