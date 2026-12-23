"""The removal's tests share this: the writer over a pool of its own, as each pod on each site has, and rows of a person's
that a removal ends or leaves."""

import asyncio
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager

import psycopg
from ashley.db.pool import PoolDatabase
from ashley.errands.bench_jobs_postgres import cancel_all
from ashley.people.postgres_removal import PostgresRemoval
from ashley.people.removal import Removal
from contract.conversations_support import scalar

KEEP_DAYS = 30


@asynccontextmanager
async def pod(url: str, from_provider: bool = False) -> AsyncGenerator[Removal]:
    database = PoolDatabase(url)
    await database.open()
    try:
        yield PostgresRemoval(database, cancel_all, KEEP_DAYS, from_provider)
    finally:
        await database.close()


def once[T](url: str, call: Callable[[Removal], Awaitable[T]], from_provider: bool = False) -> T:
    async def scenario() -> T:
        async with pod(url, from_provider) as removal:
            return await call(removal)
    return asyncio.run(asyncio.wait_for(scenario(), 25))


def conversation(url: str, household: int, kind: str = "chat") -> int:
    return int(scalar(url, "INSERT INTO conversations (household_id, kind) VALUES (%s, %s) RETURNING id", (household, kind)))


def said(url: str, household: int, conversation_id: int, speaker: int | None, owner: int | None = None) -> int:
    """A person's turn, private to `owner` when given."""
    return int(scalar(url, "INSERT INTO turns (conversation_id, household_id, author, speaker_id, text, visibility, owner_id) "
                           "VALUES (%s, %s, 'person', %s, 'x', %s, %s) RETURNING id",
                      (conversation_id, household, speaker, "shared" if owner is None else "private", owner)))


def working(url: str, household: int, conversation_id: int, said_id: int) -> None:
    scalar(url, "INSERT INTO turn_work (said_id, conversation_id, household_id, holder, claimed_until, checkpoint) "
                "VALUES (%s, %s, %s, 'h', now() + interval '1 hour', '{}') RETURNING said_id",
           (said_id, conversation_id, household))


def waiting(url: str, household: int, thread: str, conversation_id: int) -> int:
    return int(scalar(url, "INSERT INTO outbox (household_id, thread, conversation_id, medium, body) "
                           "VALUES (%s, %s, %s, 'text', 'b') RETURNING id", (household, thread, conversation_id)))


def column(url: str, query: str) -> list[int]:
    with psycopg.connect(url) as conn:
        return [int(r[0]) for r in conn.execute(query.encode()).fetchall()]
