"""Benches are searched by title and pieces by title and body, as full text: a stored `search` column on each, the
words of the text as it stands now, so no command has to keep it."""

from alembic import op

revision: str = "0148"
down_revision: str | None = "0147"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE benches
            ADD COLUMN search tsvector GENERATED ALWAYS AS (to_tsvector('english', title)) STORED;
        CREATE INDEX benches_search ON benches USING gin (search);
        ALTER TABLE bench_pieces
            ADD COLUMN search tsvector GENERATED ALWAYS AS (to_tsvector('english', title || E'\\n' || body)) STORED;
        CREATE INDEX bench_pieces_search ON bench_pieces USING gin (search)""")


def downgrade() -> None:
    op.execute("""
        DROP INDEX bench_pieces_search;
        ALTER TABLE bench_pieces DROP COLUMN search;
        DROP INDEX benches_search;
        ALTER TABLE benches DROP COLUMN search""")
