"""The keys the sweep's last pass found unreferenced and old enough, kept in Postgres (`file_orphans`) so the pass after
it may run on any pod of either site. `first_seen` is kept across passes for a key that stays. A writer that may be
storing bytes a candidate already holds deletes its row first (`ashley.looks.looks.Looks.storing`), which waits while
the sweep holds it."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from .. import services
from ..db.database import Database


class PostgresCandidates:
    async def load(self) -> frozenset[str]:
        async with services.get(Database).connection() as conn:
            cur = await conn.execute("SELECT object_key FROM file_orphans")
            return frozenset(row[0] for row in await cur.fetchall())

    async def save(self, keys: frozenset[str]) -> None:
        """Make `keys` the candidates: the rest are dropped, those new are added."""
        wanted = sorted(keys)
        async with services.get(Database).connection() as conn:
            await conn.execute("DELETE FROM file_orphans WHERE NOT (object_key = ANY(%s))", (wanted,))
            await conn.execute("INSERT INTO file_orphans (object_key) SELECT unnest(%s::text[]) ON CONFLICT DO NOTHING",
                               (wanted,))

    @asynccontextmanager
    async def holding(self, key: str) -> AsyncGenerator[bool]:
        """Whether `key` is still a candidate, its row locked until exit so a delete of the row waits."""
        async with services.get(Database).connection() as conn, conn.transaction():
            cur = await conn.execute("SELECT 1 FROM file_orphans WHERE object_key = %s FOR UPDATE", (key,))
            yield await cur.fetchone() is not None
