"""The job that erases removed people once they can no longer be put back (`erase`), a singleton under the lease
`people_erase` that `ashley.wiring.leased` starts. Nothing else may import this module, so nothing runs it without the lease
(`tests/test_people_erase_plan.py`).

A tick takes everyone due, one after another. One whose erasure raises or is not finished is left for the next tick, and
does not hold up the next person. Logs ids, counts and durations."""

import asyncio
import logging
import time
from collections import Counter

from .. import logs, services
from ..db.database import Database
from .erase import Erasure
from .people import PeopleUnavailable

log = logging.getLogger("ashley.people")
NAME = "people_erase"


async def run(keep_days: int, tick_s: float, warn_after_s: float) -> None:
    """The lease body: a tick, then `tick_s`, until cancelled. The three are `signin.json`'s `removed_keep_days`,
    `erase_tick_s` and `erase_warn_after_s`."""
    erasure = Erasure(services.get(Database), keep_days)
    while True:
        await tick(erasure, warn_after_s)
        await asyncio.sleep(tick_s)


async def tick(erasure: Erasure, warn_after_s: float) -> None:
    """Erase everyone due. A record that cannot be asked who is due ends it, logged `people.erase_tick_failed`."""
    started = time.monotonic()
    logs.info(log, "people.erase_tick_started")
    try:
        due = await erasure.due()
    except PeopleUnavailable:
        logs.warning(log, "people.erase_tick_failed", duration_ms=_since(started))
        return
    ended: Counter[str] = Counter()
    for one in due:
        try:
            done = await erasure.erase(one.person_id, one.unfinished_s if one.unfinished_s > warn_after_s else None)
        except Exception:  # `erase` has logged it; whatever it was, the next person is still due
            ended["failed"] += 1
        else:
            ended["not_due" if done is None else "finished" if done.finished else "waiting"] += 1
    logs.info(log, "people.erase_tick_finished", due=len(due), finished=ended["finished"], waiting=ended["waiting"],
              failed=ended["failed"], not_due=ended["not_due"], duration_ms=_since(started))


def _since(started: float) -> int:
    return int((time.monotonic() - started) * 1000)
