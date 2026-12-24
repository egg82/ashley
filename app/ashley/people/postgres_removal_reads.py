"""`RemovalReads` in Postgres. A count is of what the erasure after the keep period takes of theirs and is still in use:
`decisions.md`, "Removing a person shuts them out at once and ends what is running"."""

from typing import LiteralString

from ..db.database import Database
from ..db.removed import nobody_left
from .postgres import translated
from .removal_reads import Footprint, Gone, RemovalReads

UNTIL: LiteralString = "removed_at + make_interval(days => %(keep)s)"
"""When a removed person can no longer be put back; the reads, the restore and the erasure all count from this."""
LATE: LiteralString = f"(erasing_at IS NOT NULL OR {UNTIL} <= clock_timestamp())"
"""Whether that has passed, or their erasure has begun. By the clock and not `now()`, which is when the transaction began:
one that waited for `postgres.LOCK` would judge by the time before it waited."""

OWN_WAKE: LiteralString = "person_id = %(person)s AND (made_by IS NULL OR made_by = %(person)s)"
"""A wake for the person that nobody else set: the erasure deletes these, and a footprint counts the reminders of them.
One another person set is listed to its maker, so it stays."""

OWN_FACT: LiteralString = f"""(owner_id = %(person)s AND (visibility = 'private'
         OR CASE WHEN about_id IS NULL THEN visibility = 'discreet' ELSE {nobody_left("about_id")} END)
     OR about_id = %(person)s AND (owner_id = %(person)s OR {nobody_left("owner_id")}))"""
"""A fact the erasure deletes and a footprint counts. The one place that says so. Others can hear some of these: a `discreet`
one if they ask, and a `shared` or `members` one about the person that nobody else owns. A `discreet` one of theirs about
someone else stays, that person's to see. Someone erased owns nothing, so whichever of a fact's owner and the person it is
about is erased last, it goes with them."""

_FOOTPRINT: LiteralString = f"""
SELECT
    (SELECT count(*) FROM chats WHERE owner_id = p.id AND deleted_at IS NULL),
    (SELECT count(*) FROM benches WHERE owner_id = p.id AND listed),
    (SELECT count(*) FROM facts WHERE household_id = p.household_id AND valid_to IS NULL AND {OWN_FACT}),
    (SELECT count(*) FROM connections WHERE person_id = p.id),
    (SELECT count(*) FROM wakes WHERE {OWN_WAKE} AND kind = 'reminder' AND settled_at IS NULL),
    (SELECT count(*) FROM watches WHERE person_id = p.id AND state <> 'ended'),
    ARRAY(SELECT i.automation_id
          FROM (SELECT DISTINCT ON (bench_id, piece_id) bench_id, piece_id, seq, automation_id FROM bench_installs
                WHERE household_id = p.household_id AND action = 'install' AND NOT shadow AND touched
                    AND ending IS DISTINCT FROM 'refused'
                ORDER BY bench_id, piece_id, seq DESC) i
          JOIN bench_commands c ON c.bench_id = i.bench_id AND c.seq = i.seq
          JOIN benches b ON b.id = i.bench_id
          WHERE coalesce(c.person_id, b.owner_id) = p.id
          ORDER BY i.automation_id),
    EXISTS (SELECT 1 FROM proton_bridge_accounts a JOIN connections c ON c.id = a.connection_id
            WHERE c.person_id = p.id AND a.state <> 'signed_out')
FROM people p WHERE p.id = %(person)s AND p.household_id = %(household)s AND p.removed_at IS NULL"""

_REMOVED: LiteralString = f"""
SELECT p.id, p.name, p.removed_at, b.id, b.name, p.{UNTIL}, p.late
FROM (SELECT *, {LATE} AS late FROM people) p LEFT JOIN people b ON b.id = p.removed_by
WHERE p.household_id = %(household)s AND p.removed_at IS NOT NULL AND p.erased_at IS NULL
ORDER BY p.removed_at DESC, p.id"""


class PostgresRemovalReads(RemovalReads):
    def __init__(self, database: Database, keep_days: int) -> None:
        self._database = database
        self._keep_days = keep_days

    async def footprint(self, household_id: int, person_id: int) -> Footprint | None:
        with translated():
            async with self._database.connection() as conn:
                row = await (await conn.execute(_FOOTPRINT, {"household": household_id, "person": person_id})).fetchone()
        if row is None:
            return None
        return Footprint(row[0], row[1], row[2], row[3], row[4], row[5], tuple(row[6]), row[7], self._keep_days)

    async def removed(self, household_id: int) -> tuple[Gone, ...]:
        with translated():
            async with self._database.connection() as conn:
                cur = await conn.execute(_REMOVED, {"household": household_id, "keep": self._keep_days})
                return tuple(Gone(*row) for row in await cur.fetchall())
