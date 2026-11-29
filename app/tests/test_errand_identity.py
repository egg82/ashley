"""An open-ended errand keeps one identity across its checks (`wakes.first_check`, `Scheduled.first_check`), and the board
reads it: `WorkItem.errand_id`, one `open_errand` row per errand however many of its checks are listed, and an action's
cause naming the errand after its own check has left the list."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from ashley.senses.wakes import Reminder, Wakes
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, scalar
from fastapi.testclient import TestClient
from test_wakes_postgres import store
from test_work_route import BRIEF, World, client as client, got, world as world


def did(w: World, cause_id: int, summary: str = "Turned on the porch light") -> None:
    scalar(w.url, "INSERT INTO outside_actions (household_id, person_id, conversation_id, turn_id, tool, summary, tier, decision, "
                  "at, label, cause_kind, cause_id) VALUES (%s, %s, 1, 1, 'light', %s, 'runs', 'run', now(), 'Did it', "
                  "'open_errand', %s) RETURNING id", (w.home, w.alana, summary, cause_id))


def errand(w: World) -> Reminder:
    due = datetime.now(UTC) - timedelta(minutes=1)
    return Reminder(w.home, w.alana, w.alana, BRIEF, due, None, ends_at=due + timedelta(hours=3))


async def three_checks(wakes: Wakes, w: World) -> tuple[int, int, int]:
    """An errand's first check and the two after it; the first two have fired and been delivered."""
    soon = datetime.now(UTC) + timedelta(minutes=10)
    first = await wakes.schedule(errand(w))
    second = await wakes.follow_up(w.home, first, soon, "tried the lights")
    assert second is not None
    third = await wakes.follow_up(w.home, second, soon + timedelta(minutes=10), "then the music")
    assert third is not None
    for done in (first, second):
        assert await wakes.settle(done, "turn")
        await wakes.delivered(done, True)
    return first, second, third


@pytest.mark.xfail(strict=True, reason="an errand has no identity across its checks yet")
def test_every_check_of_an_errand_carries_its_first_checks_id(world: World) -> None:
    async def go() -> None:
        async with store(world.url) as wakes:
            first = await wakes.schedule(errand(world))
            second = await wakes.follow_up(world.home, first, datetime.now(UTC) + timedelta(minutes=10), "p")
            assert second is not None and await wakes.settle(first, "turn")
            other = await wakes.schedule(errand(world))
            listed = {s.id: s.first_check for s in await wakes.reminders(world.home, world.alana)}
            assert listed == {first: first, second: first, other: other}
    asyncio.run(go())


@pytest.mark.xfail(strict=True, reason="an action's cause is the occurrence, which leaves the list after one check")
def test_an_action_two_checks_back_still_names_its_errand(world: World, client: TestClient) -> None:
    async def go() -> tuple[int, int, int]:
        async with store(world.url) as wakes:
            return await three_checks(wakes, world)
    first, second, third = asyncio.run(go())
    did(world, first)
    did(world, second, "Dimmed the bedroom light")
    entries = got(client).entries
    (live,) = [i for i in entries if i.kind == "open_errand"]
    assert live.id == third and live.errand_id == first
    assert [i.cause.id for i in entries if i.kind == "action" and i.cause is not None] == [first, first]


@pytest.mark.xfail(strict=True, reason="two listed checks of one errand are two rows")
def test_two_listed_checks_of_one_errand_are_one_row(world: World, client: TestClient) -> None:
    async def go() -> int:
        async with store(world.url) as wakes:
            first = await wakes.schedule(errand(world))
            second = await wakes.follow_up(world.home, first, datetime.now(UTC) + timedelta(minutes=10), "p")
            assert second is not None and await wakes.settle(first, "turn")
            return second
    second = asyncio.run(go())
    rows = [i for i in got(client).entries if i.kind == "open_errand"]
    assert [(i.id, i.state) for i in rows] == [(second, "running")]
