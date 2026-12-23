"""What was said on a project before chats (its own thread, `bench:<id>`) becomes one chat of that project, titled as the
project is, so its page lists it and the results draw under the messages that made them. A project whose owner took no
part in any, an unlisted bench and an eval's talk get none."""

from alembic import op

revision: str = "0166"
down_revision: str | None = "0165"

_TALK = """c.thread = 'bench:' || b.id AND c.household_id = b.household_id AND NOT c.eval
              AND EXISTS (SELECT 1 FROM conversation_participants p WHERE p.conversation_id = c.id AND p.person_id = b.owner_id)
              AND EXISTS (SELECT 1 FROM turns t WHERE t.conversation_id = c.id)"""


def upgrade() -> None:
    op.execute(f"""
        WITH made AS (
            INSERT INTO chats (household_id, owner_id, title, bench_id, created_at)
            SELECT b.household_id, b.owner_id, b.title, b.id, min(c.started_at)
            FROM benches b JOIN conversations c ON c.chat_id IS NULL AND {_TALK}
            WHERE b.listed AND b.owner_id IS NOT NULL
            GROUP BY b.id
            RETURNING id, bench_id)
        UPDATE conversations c SET chat_id = made.id
        FROM made JOIN benches b ON b.id = made.bench_id
        WHERE c.chat_id IS NULL AND {_TALK}""")


def downgrade() -> None:
    op.execute("""
        WITH freed AS (
            UPDATE conversations c SET chat_id = NULL FROM chats h
            WHERE h.id = c.chat_id AND c.thread = 'bench:' || h.bench_id
            RETURNING c.id, h.id AS chat)
        DELETE FROM chats h WHERE h.id IN (SELECT chat FROM freed)
          AND NOT EXISTS (SELECT 1 FROM conversations c WHERE c.chat_id = h.id AND c.id NOT IN (SELECT id FROM freed))""")
