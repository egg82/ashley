"""Refused sign-ins in Postgres: `signin_unmapped`, found by the hash prefix the log line carries. Mapping runs the inserts
`python -m ashley.people add-person` and `add-account` run (`admin.ADD_PERSON`, `admin.ADD_ACCOUNT`), in one transaction."""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any, LiteralString

import psycopg

from .. import logs
from ..db.database import Database, DatabaseUnavailable
from ..people.admin import ADD_ACCOUNT, ADD_PERSON
from ..people.model import Person
from .identity import NOT_MAPPED, SYSTEM
from .sessions import SessionsUnavailable
from .unmapped import Refused, Unmapped

log = logging.getLogger("ashley.signin")
_PREFIX: LiteralString = "left(encode(sha256(convert_to(u.external_id, 'UTF8')), 'hex'), 12)"
_WAITING = (f"SELECT {_PREFIX}, u.username, u.last_seen_at, u.dismissed_at IS NOT NULL FROM signin_unmapped u "
            f"WHERE {NOT_MAPPED} AND (%s OR u.dismissed_at IS NULL) ORDER BY u.last_seen_at DESC")
_DISMISS = ("UPDATE signin_unmapped u SET dismissed_at = CASE WHEN %(dismissed)s THEN coalesce(u.dismissed_at, now()) END "
            f"WHERE {NOT_MAPPED} AND {_PREFIX} = %(id)s")
_SUB = f"SELECT u.external_id FROM signin_unmapped u WHERE {NOT_MAPPED} AND {_PREFIX} = %s FOR UPDATE"


class PostgresUnmapped(Unmapped):
    def __init__(self, database: Database) -> None:
        self._database = database

    @asynccontextmanager
    async def _conn(self) -> AsyncGenerator[psycopg.AsyncConnection[tuple[Any, ...]]]:
        try:
            async with self._database.connection() as conn:
                yield conn
        except DatabaseUnavailable as e:
            raise SessionsUnavailable("no database connection") from e
        except psycopg.OperationalError as e:
            raise SessionsUnavailable("database unreachable") from e

    async def waiting(self, include_dismissed: bool) -> tuple[Refused, ...]:
        async with self._conn() as conn:
            rows = await (await conn.execute(_WAITING, (include_dismissed,))).fetchall()
        return tuple(Refused(r[0], r[1], r[2], r[3]) for r in rows)

    async def dismiss(self, refused_id: str, dismissed: bool, by: int) -> bool:
        async with self._conn() as conn:
            cur = await conn.execute(_DISMISS, {"dismissed": dismissed, "id": refused_id})
        if cur.rowcount != 1:
            return False
        logs.info(log, "signin.unmapped_dismissed" if dismissed else "signin.unmapped_restored", sub=refused_id, by=by)
        return True

    async def map_to(self, refused_id: str, household_id: int, person_id: int | None, name: str | None,
                     by: int) -> Person | None:
        try:
            async with self._conn() as conn:
                found = await (await conn.execute(_SUB, (refused_id,))).fetchall()
                if len(found) != 1:
                    return None
                person = await self._person(conn, household_id, person_id, name)
                if person is None:
                    return None
                await conn.execute(ADD_ACCOUNT, (SYSTEM, found[0][0], person.id))
        except psycopg.errors.UniqueViolation:
            return None
        logs.info(log, "signin.unmapped_mapped", sub=refused_id, household=household_id, person=person.id,
                  new=person_id is None, by=by)
        return person

    @staticmethod
    async def _person(conn: psycopg.AsyncConnection[tuple[Any, ...]], household_id: int, person_id: int | None,
                      name: str | None) -> Person | None:
        if person_id is None:
            assert name is not None
            row = await (await conn.execute(ADD_PERSON, (name, household_id))).fetchone()
            return None if row is None else Person(row[0], household_id, name)
        row = await (await conn.execute("SELECT name FROM people WHERE id = %s AND household_id = %s AND removed_at IS NULL",
                                        (person_id, household_id))).fetchone()
        return None if row is None else Person(person_id, household_id, row[0])
