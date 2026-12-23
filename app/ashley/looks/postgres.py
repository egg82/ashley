"""Looks in Postgres, one row per tool call that took a look: table `bench_looks` for a person turn's, `bench_job_looks`
for a bench job's."""

import logging
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC
from typing import Any

import psycopg

from ..db.database import Database, DatabaseUnavailable
from .keys import key_of
from .looks import JobLook, Look, Looks, LooksUnavailable, NewLook

log = logging.getLogger("ashley.looks")
_LOOK = ("id, household_id, conversation_id, turn_id, call_id, bench_id, piece_id, sha256, media_type, size, "
         "looked_at")


@contextmanager
def _translated() -> Generator[None]:
    try:
        yield
    except DatabaseUnavailable as e:
        raise LooksUnavailable("no database connection") from e
    except psycopg.OperationalError as e:
        raise LooksUnavailable("database unreachable") from e


def _look(row: tuple[Any, ...]) -> Look:
    return Look(row[0], row[1], row[2], row[3], row[4], row[5], row[6], row[7], row[8], row[9],
                row[10].astimezone(UTC))


class PostgresLooks(Looks):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def storing(self, household_id: int, sha256: str) -> None:
        with _translated():
            async with self._database.connection() as conn:
                await conn.execute("DELETE FROM file_orphans WHERE object_key = %s", (key_of(household_id, sha256),))

    async def keep(self, look: NewLook) -> int:
        with _translated():
            async with self._database.connection() as conn:
                cur = await conn.execute(
                    "INSERT INTO bench_looks (household_id, conversation_id, turn_id, call_id, bench_id, piece_id, "
                    "sha256, media_type, size) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (turn_id, call_id) DO UPDATE SET bench_id = EXCLUDED.bench_id, "
                    "piece_id = EXCLUDED.piece_id, sha256 = EXCLUDED.sha256, media_type = EXCLUDED.media_type, "
                    "size = EXCLUDED.size, looked_at = now() RETURNING id",
                    (look.household_id, look.conversation_id, look.turn_id, look.call_id, look.bench_id, look.piece_id,
                     look.sha256, look.media_type, look.size))
                row = await cur.fetchone()
        assert row is not None
        return int(row[0])

    async def taken(self, household_id: int, turn_id: int, except_call: str) -> int:
        with _translated():
            async with self._database.connection() as conn:
                cur = await conn.execute("SELECT count(*) FROM bench_looks WHERE turn_id = %s AND household_id = %s "
                                         "AND call_id <> %s", (turn_id, household_id, except_call))
                row = await cur.fetchone()
        assert row is not None
        return int(row[0])

    async def keep_for_job(self, look: JobLook) -> None:
        with _translated():
            async with self._database.connection() as conn:
                await conn.execute("INSERT INTO bench_job_looks (household_id, job_id, call_id, piece_id, sha256, "
                                   "media_type, size) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                                   (look.household_id, look.job_id, look.call_id, look.piece_id, look.sha256,
                                    look.media_type, look.size))

    async def taken_by_job(self, household_id: int, job_id: int) -> int:
        with _translated():
            async with self._database.connection() as conn:
                cur = await conn.execute("SELECT count(*) FROM bench_job_looks WHERE job_id = %s AND household_id = %s",
                                         (job_id, household_id))
                row = await cur.fetchone()
        assert row is not None
        return int(row[0])

    async def in_conversation(self, household_id: int, conversation_id: int) -> list[Look]:
        with _translated():
            async with self._database.connection() as conn:
                cur = await conn.execute(f"SELECT {_LOOK} FROM bench_looks WHERE conversation_id = %s AND "
                                         "household_id = %s ORDER BY id", (conversation_id, household_id))
                rows = await cur.fetchall()
        return [_look(row) for row in rows]
