"""Removal in Postgres: `people.removed_at`, and the rows that would go on working for the person. Every write takes the
lock the admin writes take (`postgres.LOCK`) before it reads who the caller is, so it sees what the last writer
committed.

An `outbox` row names a thread, not a person, so theirs are told by each form a thread of one person's has: their web
chat, their phone, a speaker heard as them, a chat or bench they own, and a Discord DM, whose thread names only its
channel and is known by its turns being theirs alone (`turns.owner_id`, which a shared channel's never have)."""

import logging
from collections.abc import Awaitable, Callable
from typing import Any, LiteralString

import psycopg

from .. import logs
from ..db.database import Database
from .postgres import LOCK, translated
from .postgres_removal_reads import UNTIL, PostgresRemovalReads
from .removal import Removal, Removed, RemoveRefused, RestoreOutcome

log = logging.getLogger("ashley.people")
type Connection = psycopg.AsyncConnection[tuple[Any, ...]]
type CancelJobs = Callable[[Connection, int, int], Awaitable[tuple[int, ...]]]
"""Cancel every unfinished bench job of a household's person inside the caller's transaction; the ids cancelled."""

_CALLER = "SELECT admin FROM people WHERE id = %s AND household_id = %s AND removed_at IS NULL"
_REMOVE = ("UPDATE people SET removed_at = now(), removed_by = %(by)s "
           "WHERE id = %(person)s AND household_id = %(household)s AND removed_at IS NULL")
_REMOVED: LiteralString = (f"SELECT removed_at IS NULL, erased_at IS NOT NULL OR {UNTIL} <= now() "
                           "FROM people WHERE id = %(person)s AND household_id = %(household)s FOR UPDATE")
_RESTORE = "UPDATE people SET removed_at = NULL, removed_by = NULL WHERE id = %s"

_ENDS: dict[str, LiteralString] = {
    "sessions": "DELETE FROM sessions WHERE account_id IN (SELECT id FROM accounts WHERE person_id = %(person)s)",
    "subscriptions": "DELETE FROM push_subscriptions WHERE person_id = %(person)s",
    "proposals": "DELETE FROM proposals WHERE made_by = %(person)s",
    "turns": "DELETE FROM turn_work WHERE said_id IN "
             "(SELECT id FROM turns WHERE speaker_id = %(person)s OR owner_id = %(person)s)",
    "messages": """
DELETE FROM outbox o WHERE o.household_id = %(household)s AND (
    o.thread IN ('person:' || %(person)s::bigint || ':web', 'push:' || %(person)s::bigint)
    OR starts_with(o.thread, 'device:speaker:' || %(person)s::bigint || ':')
    OR EXISTS (SELECT 1 FROM chats c WHERE c.owner_id = %(person)s AND o.thread = 'chat:' || c.id)
    OR EXISTS (SELECT 1 FROM benches b WHERE b.owner_id = %(person)s AND o.thread = 'bench:' || b.id)
    OR (starts_with(o.thread, 'discord:') AND EXISTS (
        SELECT 1 FROM turns t WHERE t.conversation_id = o.conversation_id AND t.owner_id = %(person)s)))""",
}
"""What the removal deletes, by the name its count is logged under."""


class PostgresRemoval(PostgresRemovalReads, Removal):
    """`keep_days` is how long a removed person can be put back; `admins_from_provider` is whether the sign-in provider's
    group decides who is an admin (`ADMIN_GROUP` set): `people.admin` is then not read, and the caller's session, which
    a removal deletes, is what said they are one."""

    def __init__(self, database: Database, cancel_jobs: CancelJobs, keep_days: int,
                 admins_from_provider: bool = False) -> None:
        super().__init__(database, keep_days)
        self._cancel_jobs = cancel_jobs
        self._admins_from_provider = admins_from_provider

    async def remove(self, household_id: int, person_id: int, by: int) -> Removed | RemoveRefused:
        if person_id == by:
            return "yourself"
        whose = {"household": household_id, "person": person_id, "by": by}
        with translated():
            async with self._database.connection() as conn:
                if not await self._admin_now(conn, household_id, by):
                    return "not_admin"
                if (await conn.execute(_REMOVE, whose)).rowcount != 1:
                    return "not_found"
                ended = {name: (await conn.execute(statement, whose)).rowcount for name, statement in _ENDS.items()}
                jobs = await self._cancel_jobs(conn, household_id, person_id)
        logs.info(log, "people.person_removed", household=household_id, person=person_id, by=by, **ended, jobs=len(jobs))
        return Removed(jobs)

    async def restore(self, household_id: int, person_id: int, by: int) -> RestoreOutcome:
        with translated():
            async with self._database.connection() as conn:
                if not await self._admin_now(conn, household_id, by):
                    return "not_admin"
                row = await (await conn.execute(
                    _REMOVED, {"keep": self._keep_days, "person": person_id, "household": household_id})).fetchone()
                if row is None:
                    return "not_found"
                here, late = row
                if here:
                    return "restored"
                if late:
                    return "expired"
                await conn.execute(_RESTORE, (person_id,))
        logs.info(log, "people.person_restored", household=household_id, person=person_id, by=by)
        return "restored"

    async def _admin_now(self, conn: Connection, household_id: int, by: int) -> bool:
        """Whether the caller is still of the household and an admin, read behind the lock."""
        await conn.execute(LOCK)
        row = await (await conn.execute(_CALLER, (by, household_id))).fetchone()
        return row is not None and (self._admins_from_provider or bool(row[0]))
