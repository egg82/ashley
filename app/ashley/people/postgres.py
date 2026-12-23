"""People in Postgres. One transaction per call; a read of several tables sees one snapshot."""

import logging
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any, LiteralString

import psycopg

from .. import logs
from ..db.database import Database, DatabaseUnavailable
from .model import Account, Household, Person, QuietHours
from .people import People, PeopleUnavailable

log = logging.getLogger("ashley.people")
LOCK = "SELECT pg_advisory_xact_lock(hashtextextended('people:admin', 0))"
"""Serialises every write of who is an admin or who is of a household (`postgres_admins`, `postgres_removal`)."""


@contextmanager
def translated() -> Generator[None]:
    try:
        yield
    except DatabaseUnavailable as e:
        raise PeopleUnavailable("no database connection") from e
    except psycopg.OperationalError as e:
        raise PeopleUnavailable("database unreachable") from e


QUIET_COLUMNS = "p.quiet_from, p.quiet_to, p.quiet_timezone"


def person_of(row: tuple[Any, ...]) -> Person:
    """A `Person` from `id, household_id, name, admin, quiet_from, quiet_to, quiet_timezone`."""
    quiet = None if row[4] is None else QuietHours(row[4], row[5], row[6])
    return Person(row[0], row[1], row[2], row[3], quiet)


async def members(conn: psycopg.AsyncConnection[tuple[Any, ...]], household_id: int,
                  admin: LiteralString) -> tuple[tuple[Person, ...], tuple[Person, ...]]:
    """The household's people and those removed from it, each by id. `admin` is the SQL that says whether `p` is an
    admin; a removed person never is."""
    cur = await conn.execute(
        f"SELECT p.id, p.household_id, p.name, p.removed_at IS NULL AND {admin}, {QUIET_COLUMNS}, p.removed_at IS NULL "
        "FROM people p WHERE p.household_id = %s ORDER BY p.id", (household_id,))
    rows = await cur.fetchall()
    return tuple(person_of(r) for r in rows if r[7]), tuple(person_of(r) for r in rows if not r[7])


_APP_ADMIN = "p.admin"
_PROVIDER_ADMIN = (
    "EXISTS (SELECT 1 FROM sessions s JOIN accounts a ON a.id = s.account_id "
    "WHERE a.person_id = p.id AND s.admin AND s.expires_at > now())"
)


class PostgresPeople(People):
    """`admins_from_provider` is whether the sign-in provider's group decides who is an admin (`ADMIN_GROUP` set): a
    person is then one while a live session of theirs says so (`sessions.admin`), else as `people.admin` says."""

    def __init__(self, database: Database, admins_from_provider: bool = False) -> None:
        self._database = database
        self._admin: LiteralString = _PROVIDER_ADMIN if admins_from_provider else _APP_ADMIN

    async def household(self, household_id: int) -> Household | None:
        with translated():
            async with self._database.connection() as conn:
                await conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                cur = await conn.execute(
                    "SELECT id, name, timezone, profile, locale, unit_system, clock, latitude, longitude FROM households "
                    "WHERE id = %s", (household_id,))
                row = await cur.fetchone()
                if row is None:
                    return None
                people, past = await members(conn, household_id, self._admin)
        return Household(row[0], row[1], row[2], row[3], people, row[4], row[5], row[6], row[7], row[8], past)

    async def person_for(self, system: str, external_id: str) -> Person | None:
        with translated():
            async with self._database.connection() as conn:
                cur = await conn.execute(
                    f"SELECT p.id, p.household_id, p.name, false, {QUIET_COLUMNS} FROM accounts a "
                    "JOIN people p ON p.id = a.person_id AND p.household_id = a.household_id "
                    "WHERE a.system = %s AND a.external_id = %s AND p.removed_at IS NULL",
                    (system, external_id),
                )
                row = await cur.fetchone()
        return None if row is None else person_of(row)

    async def accounts(self, household_id: int, system: str) -> tuple[Account, ...]:
        with translated():
            async with self._database.connection() as conn:
                cur = await conn.execute(
                    "SELECT a.id, a.household_id, a.person_id, a.system, a.external_id FROM accounts a "
                    "JOIN people p ON p.id = a.person_id "
                    "WHERE a.household_id = %s AND a.system = %s AND p.removed_at IS NULL ORDER BY a.id",
                    (household_id, system),
                )
                rows = await cur.fetchall()
        logs.info(log, "people.accounts", household=household_id, system=system, count=len(rows))
        return tuple(Account(*r) for r in rows)
