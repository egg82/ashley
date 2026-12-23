"""The outside record in Postgres: `outside_actions`, one row per change she made that nobody asked for in that turn,
with its cause, undo and connection in plain columns (null on rows kept before them), its `visibility` (`private` on a
row that does not say) and whether that undo was taken (`undone_*`),
`outside_writes`, one row per list entity a tainted turn wrote, and `kept_quiet`, one row per unprompted turn she kept
quiet."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any, LiteralString

import psycopg

from ..db.database import Database, DatabaseUnavailable
from ..undo import undo_of
from .outside_record import (CauseKind, DoneAction, HouseholdAction, OutsideRecord, OutsideRecordUnavailable, QuietEntry, QuietLately,
                             Recorded, Settled, Why, cause_of, undone_of)

_COLUMNS: LiteralString = ("household_id, person_id, conversation_id, turn_id, tool, summary, tier, reason, explanation, at, label, "
            "cause_kind, cause_id, undo_kind, undo_ref, undo_within, connection_id, visibility")
_KEPT: LiteralString = "id, " + _COLUMNS + ", undone_at, undone_by, undone_how"
# `ashley.hearing.MAY_HEAR` with no speaker passes `shared` alone; a test holds the two together.
_HOUSEHOLD: LiteralString = (
    "SELECT id, label, summary, at, undone_at, undone_by, undone_how FROM outside_actions "
    "WHERE household_id = %s AND visibility = 'shared' "
    "AND NOT EXISTS (SELECT FROM conversations c WHERE c.id = outside_actions.conversation_id AND c.eval) "
    "ORDER BY at DESC, id DESC LIMIT %s")


class PostgresOutsideRecord(OutsideRecord):
    def __init__(self, database: Database, actions_keep_s: float, writes_keep_s: float, quiet_keep_s: float) -> None:
        self._database = database
        self._actions_keep_s = actions_keep_s
        self._writes_keep_s = writes_keep_s
        self._quiet_keep_s = quiet_keep_s

    async def done(self, action: DoneAction) -> None:
        cause, undo = action.cause, action.undo
        await self._run(
            "WITH made AS (INSERT INTO outside_actions (household_id, person_id, conversation_id, turn_id, tool, summary, "
            "tier, decision, reason, explanation, at, label, cause_kind, cause_id, undo_kind, undo_ref, undo_within, "
            "connection_id, visibility) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, 'run', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)) "
            "DELETE FROM outside_actions WHERE at < now() - make_interval(secs => %s)",
            (action.household_id, action.person_id, action.conversation_id, action.turn_id, action.tool, action.summary,
             action.tier, action.reason, action.explanation, action.at, action.label,
             None if cause is None else cause.kind, None if cause is None else cause.id,
             None if undo is None else undo.kind, None if undo is None else undo.ref,
             None if undo is None else undo.within, action.connection_id, action.visibility, self._actions_keep_s))

    async def of_turn(self, conversation_id: int, turn_id: int) -> tuple[DoneAction, ...]:
        rows = await self._rows(
            "SELECT " + _COLUMNS + " FROM outside_actions WHERE conversation_id = %s AND turn_id = %s ORDER BY id",
            (conversation_id, turn_id))
        return tuple(_action(r) for r in rows)

    async def of_person(self, household_id: int, person_id: int, limit: int) -> tuple[Recorded, ...]:
        rows = await self._rows(
            "SELECT " + _KEPT + " FROM outside_actions WHERE household_id = %s AND person_id = %s "
            "AND NOT EXISTS (SELECT FROM conversations c WHERE c.id = outside_actions.conversation_id AND c.eval) "
            "ORDER BY at DESC, id DESC LIMIT %s", (household_id, person_id, limit))
        return tuple(_recorded(r) for r in rows)

    async def of_household(self, household_id: int, limit: int) -> tuple[HouseholdAction, ...]:
        rows = await self._rows(_HOUSEHOLD, (household_id, limit))
        return tuple(_household(r) for r in rows)

    async def of_causes(self, household_id: int, person_id: int, kind: CauseKind, ids: Sequence[int]) -> tuple[Recorded, ...]:
        rows = await self._rows(
            "SELECT " + _KEPT + " FROM outside_actions WHERE household_id = %s AND person_id = %s AND cause_kind = %s "
            "AND cause_id = ANY(%s) ORDER BY at DESC, id DESC", (household_id, person_id, kind, list(ids)))
        return tuple(_recorded(r) for r in rows)

    async def one(self, household_id: int, person_id: int, action_id: int) -> Recorded | None:
        rows = await self._rows(
            "SELECT " + _KEPT + " FROM outside_actions WHERE id = %s AND household_id = %s AND person_id = %s",
            (action_id, household_id, person_id))
        return _recorded(rows[0]) if rows else None

    async def claim_undo(self, household_id: int, person_id: int, action_id: int, claim_s: float) -> bool:
        rows = await self._rows(
            "UPDATE outside_actions SET undone_at = now(), undone_by = %s, undone_how = 'undoing' "
            "WHERE id = %s AND household_id = %s AND person_id = %s AND undo_kind IS NOT NULL AND (undone_at IS NULL "
            "OR undone_how = 'undoing' AND undone_at < now() - make_interval(secs => %s)) RETURNING id",
            (person_id, action_id, household_id, person_id, claim_s))
        return bool(rows)

    async def settle_undo(self, action_id: int, how: Settled | None) -> None:
        if how is None:
            await self._run("UPDATE outside_actions SET undone_at = NULL, undone_by = NULL, undone_how = NULL "
                            "WHERE id = %s AND undone_how = 'undoing'", (action_id,))
            return
        await self._run("UPDATE outside_actions SET undone_at = now(), undone_how = %s "
                        "WHERE id = %s AND undone_how = 'undoing'", (how, action_id))

    async def wrote(self, household_id: int, entity: str, at: datetime) -> None:
        await self._run(
            "WITH made AS (INSERT INTO outside_writes (household_id, entity, at) VALUES (%s, %s, %s) "
            "ON CONFLICT (household_id, entity) DO UPDATE SET at = excluded.at) "
            "DELETE FROM outside_writes WHERE at < now() - make_interval(secs => %s)",
            (household_id, entity, at, self._writes_keep_s))

    async def written(self, household_id: int, entities: Sequence[str]) -> bool:
        rows = await self._rows(
            "SELECT 1 FROM outside_writes WHERE household_id = %s AND entity = ANY(%s) "
            "AND at > now() - make_interval(secs => %s) LIMIT 1", (household_id, list(entities), self._writes_keep_s))
        return bool(rows)

    async def quieted(self, entry: QuietEntry) -> None:
        cause = entry.cause
        await self._run(
            "WITH made AS (INSERT INTO kept_quiet (household_id, person_id, conversation_id, at, why, score, cause_kind, "
            "cause_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)) "
            "DELETE FROM kept_quiet WHERE at < now() - make_interval(secs => %s)",
            (entry.household_id, entry.person_id, entry.conversation_id, entry.at, entry.why, entry.score,
             None if cause is None else cause.kind, None if cause is None else cause.id, self._quiet_keep_s))

    async def quiet_of_person(self, household_id: int, person_id: int, latest: int) -> QuietLately | None:
        rows = await self._rows(
            "SELECT id, household_id, person_id, conversation_id, at, why, score, cause_kind, cause_id, "
            "count(*) OVER () FROM kept_quiet WHERE household_id = %s AND person_id = %s "
            "AND at > now() - make_interval(secs => %s) ORDER BY at DESC, id DESC LIMIT %s",
            (household_id, person_id, self._quiet_keep_s, latest))
        if not rows:
            return None
        return QuietLately(int(rows[0][9]), int(rows[0][0]), tuple(_quiet(r[1:9]) for r in rows))

    async def _run(self, query: LiteralString, params: tuple[Any, ...]) -> None:
        try:
            async with self._database.connection() as conn:
                await conn.execute(query, params)
        except (DatabaseUnavailable, psycopg.Error) as e:
            raise OutsideRecordUnavailable("database unavailable") from e

    async def _rows(self, query: LiteralString, params: tuple[Any, ...]) -> list[tuple[Any, ...]]:
        try:
            async with self._database.connection() as conn:
                cur = await conn.execute(query, params)
                return await cur.fetchall()
        except (DatabaseUnavailable, psycopg.Error) as e:
            raise OutsideRecordUnavailable("database unavailable") from e


def _text(value: Any) -> str | None:
    return None if value is None else str(value)


def _recorded(r: tuple[Any, ...]) -> Recorded:
    """A row of `_KEPT` as `Recorded`."""
    return Recorded(int(r[0]), _action(r[1:19]), undone_of(r[19], None if r[20] is None else int(r[20]), _text(r[21])))


def _action(r: tuple[Any, ...]) -> DoneAction:
    """A row of `_COLUMNS` as a `DoneAction`."""
    return DoneAction(int(r[0]), int(r[1]), int(r[2]), int(r[3]), str(r[4]), str(r[5]), str(r[6]), _text(r[7]),
                      _text(r[8]), r[9], str(r[10]), cause_of(_text(r[11]), None if r[12] is None else int(r[12])),
                      undo_of(_text(r[13]), _text(r[14]), _text(r[15])),
                      None if r[16] is None else int(r[16]), "shared" if r[17] == "shared" else "private")


def _household(r: tuple[Any, ...]) -> HouseholdAction:
    """A row of `_HOUSEHOLD` as a `HouseholdAction`."""
    undone = undone_of(r[4], None if r[5] is None else int(r[5]), _text(r[6]))
    return HouseholdAction(int(r[0]), str(r[1]), str(r[2]), r[3], None if undone is None else undone.how)


def _quiet(r: tuple[Any, ...]) -> QuietEntry:
    """A row of `kept_quiet` (without its id and count) as a `QuietEntry`."""
    why: Why = r[4]
    return QuietEntry(int(r[0]), None if r[1] is None else int(r[1]), int(r[2]), r[3], why,
                      None if r[5] is None else float(r[5]),
                      cause_of(_text(r[6]), None if r[7] is None else int(r[7])))
