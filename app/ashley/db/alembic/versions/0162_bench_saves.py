"""Saved pieces (`ashley.workshop.saves`): one row for each piece the bench holds saved, by the command `seq` that saved
it. A row stays while the piece is removed or shelved, since an undo or a restore brings the piece back saved; a read
shows only rows whose piece is on the layout or the shelf. `id` orders a person's saves across benches, newest first,
and is the cursor that pages them."""

from alembic import op

revision: str = "0162"
down_revision: str | None = "0161"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bench_saves (
            id bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
            bench_id bigint NOT NULL,
            household_id bigint NOT NULL,
            piece_id integer NOT NULL,
            seq integer NOT NULL CHECK (seq >= 1),
            saved_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (bench_id, piece_id),
            FOREIGN KEY (bench_id, household_id) REFERENCES benches (id, household_id)
        )""")


def downgrade() -> None:
    op.execute("DROP TABLE bench_saves")
