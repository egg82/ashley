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

    async def list_bench(self, owner: Owner, bench_id: int, title: str) -> Bench | None:
        if not title.strip() or len(title) > self._rules.title_max_chars or has_nul(title):
            raise ValueError("a bench's title is 1 to title_max_chars characters, not only whitespace, with no NUL")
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
