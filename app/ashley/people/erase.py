"""Erases what was a removed person's alone once they can no longer be put back (`decisions.md`, "Erasing a person is a
plan built from the list").

**Not wired: nothing starts it, and it cannot be built.** `Erasure` raises `Uncovered` over the real list until
`erase_steps.NOT_BUILT` is empty, and no module may import this one before then (`tests/test_people_erase_plan.py`). It
does not set `people.erased_at` yet either."""

import logging
import time
from collections.abc import Sequence
from typing import LiteralString

from .. import logs
from ..db.database import Database
from .erase_steps import BATCH, Step, plan
from .postgres import LOCK, translated
from .postgres_removal_reads import LATE
from .references import REFERENCES, Reference

log = logging.getLogger("ashley.people")

_CLAIM: LiteralString = (
    "UPDATE people SET erasing_at = coalesce(erasing_at, clock_timestamp()) "
    f"WHERE id = %(person)s AND removed_at IS NOT NULL AND erased_at IS NULL AND {LATE} RETURNING id")
"""Begins every transaction that erases, behind `LOCK`: no row means they are not due, or were put back, and nothing may
be written. It asks what a restore asks (`LATE`), so whichever of the two takes the lock first shuts the other out."""


class Erasure:
    """`keep_days` is how long a removed person can be put back. Raises Uncovered when a reference has no step."""

    def __init__(self, database: Database, keep_days: int, references: Sequence[Reference] = REFERENCES,
                 batch: int = BATCH) -> None:
        self._database = database
        self._keep_days = keep_days
        self._steps = plan(references)
        self._batch = batch

    async def erase(self, person_id: int) -> dict[str, int] | None:
        """Run every step for the person, each in transactions of its own, and answer the rows each changed, not counting
        those a key cascades to. None when they are not due, having changed nothing. One that was interrupted is run again
        from the first step. Raises PeopleUnavailable; what was already committed stays so."""
        started = time.monotonic()
        logs.info(log, "people.erase_started", person=person_id, steps=len(self._steps))
        changed: dict[str, int] = {}
        for step in self._steps:
            try:
                rows = await self._run(step, person_id)
            except Exception:
                logs.error(log, "people.erase_failed", exc=True, person=person_id, step=step.name, done=len(changed),
                           duration_ms=_since(started))
                raise
            if rows is None:
                logs.info(log, "people.erase_not_due", person=person_id, step=step.name, done=len(changed),
                          duration_ms=_since(started))
                return None
            changed[step.name] = rows
        logs.info(log, "people.erase_finished", person=person_id, steps=len(changed), rows=sum(changed.values()),
                  duration_ms=_since(started))
        return changed

    async def _run(self, step: Step, person_id: int) -> int | None:
        """The rows the step changed; None when a transaction of it found them not due."""
        total = 0
        while (rows := await self._transaction(step, person_id)) is not None:
            total += rows
            if step.pick is None or rows == 0:
                return total
        return None

    async def _transaction(self, step: Step, person_id: int) -> int | None:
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
                return sum([(await conn.execute(statement, params)).rowcount
                            for statement in step.statements])


def _since(started: float) -> int:
    return int((time.monotonic() - started) * 1000)
