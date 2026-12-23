"""The looks a bench job's worker took, one row per tool call: recorded against the job, so they count against the job's
cap and never a person turn's. The picture is an object in the object store and this row names it."""

from alembic import op

revision: str = "0167"
down_revision: str | None = "0166"


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE bench_job_looks (
            id bigserial PRIMARY KEY,
            household_id bigint NOT NULL,
            job_id bigint NOT NULL REFERENCES bench_jobs (id) ON DELETE CASCADE,
            call_id text NOT NULL,
            piece_id bigint NOT NULL,
            sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
            media_type text NOT NULL,
            size integer NOT NULL CHECK (size > 0),
            looked_at timestamptz NOT NULL DEFAULT now()
        );

        CREATE INDEX bench_job_looks_job ON bench_job_looks (job_id);
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE bench_job_looks")
