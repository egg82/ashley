"""Erases what was a removed person's alone once they can no longer be put back (`decisions.md`, "Erasing a person is a
plan built from the list"). `erase_job` is what runs it, and **nothing starts that yet**."""

import logging
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import LiteralString

from .. import logs
from ..db.database import Database
from .erase_steps import BATCH, END, Step, plan
from .postgres import LOCK, translated
from .postgres_removal_reads import LATE, UNTIL
from .references import REFERENCES, Reference

log = logging.getLogger("ashley.people")

_CLAIM: LiteralString = (
    "UPDATE people SET erasing_at = coalesce(erasing_at, clock_timestamp()) "
    f"WHERE id = %(person)s AND removed_at IS NOT NULL AND erased_at IS NULL AND {LATE} RETURNING id")
"""Begins every transaction that erases, behind `LOCK`: no row means they are not due, or were put back, and nothing may
be written. It asks what a restore asks (`LATE`), so whichever of the two takes the lock first shuts the other out."""


_DUE: LiteralString = (
    f"SELECT id, extract(epoch FROM clock_timestamp() - coalesce(erasing_at, {UNTIL})) FROM people "
    f"WHERE removed_at IS NOT NULL AND erased_at IS NULL AND {LATE} ORDER BY removed_at, id")


@dataclass(frozen=True)
class Due:
    """Someone to erase. `unfinished_s` is how long their erasure has been going, from when it began, or from when they
    could first be erased if it never has."""

    person_id: int
    unfinished_s: float


@dataclass(frozen=True)
class Erased:
    """What one run of an erasure did: `changed`, the rows each step changed, not counting those a key cascades to, and
    `waiting`, the rows a step had to leave for a later run, by step. A step with none left is not in it."""

    changed: dict[str, int]
    waiting: dict[str, int]

    @property
    def finished(self) -> bool:
        """Whether nothing of theirs is left to erase. While it is false the person is not erased, and is run again."""
        return not self.waiting


class Erasure:
    """`keep_days` is how long a removed person can be put back. Raises Uncovered when a reference has no step."""

    def __init__(self, database: Database, keep_days: int, references: Sequence[Reference] = REFERENCES,
                 batch: int = BATCH) -> None:
        self._database = database
        self._keep_days = keep_days
        self._steps = plan(references)
        self._batch = batch

    async def due(self) -> tuple[Due, ...]:
        """Everyone to be erased and not yet, the longest removed first. Raises PeopleUnavailable."""
        with translated():
            async with self._database.connection() as conn:
                found = await conn.execute(_DUE, {"keep": self._keep_days})
                return tuple(Due(int(row[0]), float(row[1])) for row in await found.fetchall())

    async def erase(self, person_id: int, overdue_s: float | None = None) -> Erased | None:
        """Run every step for the person, each in transactions of its own. None when they are not due, having changed
        nothing. A `finished` one has set `people.erased_at`. One that was interrupted, or is not `finished`, is run again
        from the first step. `overdue_s` is how long it has been unfinished, given when that is too long: a run that ends
        unfinished is then logged at warning too. Raises PeopleUnavailable, or the database's own error when a row written
        meanwhile refuses a step; what was already committed stays so."""
        started = time.monotonic()
        logs.info(log, "people.erase_started", person=person_id, steps=len(self._steps))
        changed: dict[str, int] = {}
        waiting: dict[str, int] = {}
        for step in self._steps:
            if step is END and waiting:
                break
            try:
                ran = await self._run(step, person_id)
            except Exception:
                logs.error(log, "people.erase_failed", exc=True, person=person_id, step=step.name, done=len(changed),
                           duration_ms=_since(started))
                _overdue(person_id, overdue_s, step.name, changed, None)
                raise
            if ran is None:
                logs.info(log, "people.erase_not_due", person=person_id, step=step.name, done=len(changed),
                          duration_ms=_since(started))
                return None
            changed[step.name], left = ran
            if left:
                waiting[step.name] = left
        logs.info(log, "people.erase_waiting" if waiting else "people.erase_finished", person=person_id,
                  steps=len(changed), rows=sum(changed.values()), left=sum(waiting.values()), duration_ms=_since(started))
        if waiting:
            _overdue(person_id, overdue_s, ",".join(waiting), changed, sum(waiting.values()))
        return Erased(changed, waiting)

    async def _run(self, step: Step, person_id: int) -> tuple[int, int] | None:
        """The rows the step changed and those it left; None when a transaction of it found them not due."""
        total = 0
        while (ran := await self._transaction(step, person_id)) is not None:
            rows, left = ran
            total += rows
            if step.pick is None or rows == 0:
                return total, left
        return None

    async def _transaction(self, step: Step, person_id: int) -> tuple[int, int] | None:
        params: dict[str, object] = {"person": person_id}
        with translated():
            async with self._database.connection() as conn:
                await conn.execute(LOCK)
                claimed = await conn.execute(_CLAIM, {"person": person_id, "keep": self._keep_days})
                if claimed.rowcount != 1:
                    return None
                if step.pick is not None:
                    picked = await conn.execute(step.pick, {**params, "batch": self._batch})
                    params["ids"] = [row[0] for row in await picked.fetchall()]
                rows = sum([(await conn.execute(statement, params)).rowcount
                            for statement in step.statements])
                if step.left is None:
                    return rows, 0
                counted = await (await conn.execute(step.left, params)).fetchone()
                return rows, 0 if counted is None else int(counted[0])


def _overdue(person_id: int, overdue_s: float | None, step: str, changed: dict[str, int], left: int | None) -> None:
    """`left` is None when the run failed at `step`, and nothing was counted."""
    if overdue_s is None:
        return
    counted = {} if left is None else {"left": left}
    logs.warning(log, "people.erase_overdue", person=person_id, step=step, done=len(changed), rows=sum(changed.values()),
                 unfinished_s=int(overdue_s), **counted)


def _since(started: float) -> int:
    return int((time.monotonic() - started) * 1000)
