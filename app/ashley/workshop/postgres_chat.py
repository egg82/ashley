"""`chat_benches.ChatBenches` in Postgres."""

import logging

from .. import logs
from ..db.database import Database
from ..text import has_nul
from . import postgres_file as filing
from . import postgres_rows as rows
from .chat_benches import ChatBenches
from .errors import BenchNotFound
from .model import Bench, Owner
from .postgres_errors import translated
from .rules import Rules

log = logging.getLogger("ashley.workshop")


class PostgresChatBenches(ChatBenches):
    _database: Database
    _rules: Rules

    def _titled(self, title: str) -> None:
        if not title.strip() or len(title) > self._rules.title_max_chars or has_nul(title):
            raise ValueError("a bench's title is 1 to title_max_chars characters, not only whitespace, with no NUL")

    async def open_for_chat(self, owner: Owner, chat_id: int, title: str, listed: bool = True) -> Bench | None:
        self._titled(title)
        with translated():
            async with self._database.connection() as conn:
                cur = await conn.execute(
                    "SELECT bench_id FROM chats WHERE id = %s AND household_id = %s AND owner_id = %s "
                    "AND deleted_at IS NULL FOR UPDATE", (chat_id, owner.household_id, owner.person_id))
                row = await cur.fetchone()
                if row is None or row[0] is not None:
                    return None
                bench = await rows.insert_bench(conn, owner, title, listed)
                await conn.execute("UPDATE chats SET bench_id = %s WHERE id = %s", (bench.id, chat_id))
        logs.info(log, "workshop.opened", bench=bench.id, person=owner.person_id, chat=chat_id)
        return bench

    async def join_chat(self, owner: Owner, chat_id: int, bench_id: int) -> bool:
        with translated():
            async with self._database.connection() as conn:
                cur = await conn.execute(
                    "UPDATE chats SET bench_id = %(bench)s WHERE id = %(chat)s AND household_id = %(household)s "
                    "AND owner_id = %(owner)s AND deleted_at IS NULL AND bench_id IS NULL AND EXISTS (SELECT 1 FROM benches "
                    "WHERE id = %(bench)s AND household_id = %(household)s AND owner_id = %(owner)s) RETURNING id",
                    {"bench": bench_id, "chat": chat_id, "household": owner.household_id, "owner": owner.person_id})
                joined = await cur.fetchone() is not None
        logs.info(log, "workshop.joined", bench=bench_id, chat=chat_id, now=joined)
        return joined

    async def list_bench(self, owner: Owner, bench_id: int, title: str) -> Bench | None:
        self._titled(title)
        with translated():
            async with self._database.connection() as conn:
                found = await rows.bench(conn, owner, bench_id, lock=True)
                if found is None:
                    raise BenchNotFound(str(bench_id))
                if not await filing.loose(conn, found[0]):
                    return None
                listed = await rows.list_bench(conn, owner, bench_id, title)
        logs.info(log, "workshop.listed", bench=bench_id)
        return listed
