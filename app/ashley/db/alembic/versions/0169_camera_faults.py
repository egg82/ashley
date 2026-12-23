"""A camera's lasting fault (a printer out of filament), one row per camera and code: when its occurrence began, which is
the time its detection carries, and when it was last seen."""

from alembic import op

revision: str = "0169"
down_revision: str | None = "0166"


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE camera_faults (
            household_id bigint NOT NULL REFERENCES households (id) ON DELETE CASCADE,
            camera_id text NOT NULL,
            code text NOT NULL,
            began_at timestamptz NOT NULL,
            seen_at timestamptz NOT NULL,
            PRIMARY KEY (household_id, camera_id, code)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE camera_faults")
