"""Chats: a person's named row grouping conversations (`chats`), soft-deleted by `deleted_at`. A conversation names its
chat (`conversations.chat_id`, null until it forms one), and a bench made for a chat is `benches.listed = false`, kept
out of the bench lists. Every reference carries the household."""

from alembic import op

revision: str = "0161"
down_revision: str | None = "0160"


def upgrade() -> None:
    op.execute(r"""
        CREATE TABLE chats (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            household_id bigint NOT NULL,
            owner_id bigint NOT NULL,
            title text NOT NULL CHECK (title ~ '\S'),
            bench_id bigint,
            created_at timestamptz NOT NULL DEFAULT now(),
            deleted_at timestamptz,
            UNIQUE (id, household_id),
            FOREIGN KEY (owner_id, household_id) REFERENCES people (id, household_id),
            FOREIGN KEY (bench_id, household_id) REFERENCES benches (id, household_id)
        );

        CREATE INDEX chats_by_owner ON chats (household_id, owner_id) WHERE deleted_at IS NULL;

        ALTER TABLE conversations ADD COLUMN chat_id bigint,
            ADD CONSTRAINT conversations_chat_fkey FOREIGN KEY (chat_id, household_id) REFERENCES chats (id, household_id);

        CREATE INDEX conversations_by_chat ON conversations (chat_id) WHERE chat_id IS NOT NULL;

        ALTER TABLE benches ADD COLUMN listed boolean NOT NULL DEFAULT true;
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE benches DROP COLUMN listed;
        ALTER TABLE conversations DROP COLUMN chat_id;
        DROP TABLE chats;
    """)
