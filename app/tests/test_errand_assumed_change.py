"""A correction replaces what she assumed: `change_reminder` on an open-ended errand takes `assumed` as `remind` does, and
the change sets the live check's reading to what she gives (none when she gives none) and clears its confirmation, which
the next check copies. The card shows the live check's reading and wording, never one she has abandoned, and confirming
confirms the reading that stands."""

import asyncio
import json
from dataclasses import replace

import pytest
from ashley.inference.model import ToolCall
from ashley.senses.assumed import Assumed
from ashley.senses.wakes import Scheduled, Wakes
from ashley.tools import reminder_specs
from ashley.tools.reminders import ReminderTools
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, run
from fastapi.testclient import TestClient
from test_errand_assumed import NEXT_WEEK, USUAL, asked, later, pairs, set_errand
from test_errand_assumed_route import an_errand, card, confirm
from test_reminder_tools import WHAT, World, soon, world
from test_wakes_postgres import store
from test_work_route import World as RouteWorld, client as client, world as route_world

PENDING = pytest.mark.xfail(strict=True, reason="change_reminder does not replace what she assumed yet (#141)")
WEEK_AFTER = {"said": "next week", "taken_as": "Mon 7 – Fri 11 Dec"}


async def next_check(wakes: Wakes, w: RouteWorld, first: int) -> Scheduled:
    """The errand's first check fired and settled, and the next it set, which is now the live one."""
    (found,) = [s for s in await wakes.reminders(w.home, w.alana) if s.id == first]
    second = await wakes.follow_up(w.home, first, found.reminder.due_at, "asked the practice")
    assert second is not None and await wakes.settle(first, "turn")
    (live,) = [s for s in await wakes.reminders(w.home, w.alana) if s.id == second]
    return live


async def change(w: World, args: dict[str, object]) -> str:
    got = await ReminderTools(w.home, w.alana, private=True).call(ToolCall("c2", "change_reminder", args))
    assert not got.is_error, got.content
    return got.content


@PENDING
def test_change_reminder_offers_assumed_with_a_short_description() -> None:
    prop = json.loads(json.dumps(reminder_specs.change_reminder().parameters))["properties"]["assumed"]
    assert prop["type"] == "array" and prop["maxItems"] == 3 and prop["items"]["required"] == ["said", "taken_as"]
    assert len(prop["description"]) <= 80


@PENDING
def test_a_change_replaces_what_she_assumed_and_clears_its_confirmation_and_the_next_check_copies_it(db_url: str) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            first = await set_errand(w, asked())
            assert await w.wakes.confirm_assumed(w.home, w.alana, first)
            await change(w, {"id": first, "assumed": [WEEK_AFTER]})
            second = await w.wakes.follow_up(w.home, first, await later(w, first, 2), "p")
            assert second is not None
            checks = await w.wakes.errand_checks(w.home, w.alana, first)
            assert [pairs(c.reminder) for c in checks] == [[("next week", "Mon 7 – Fri 11 Dec")]] * 2
            assert [c.assumed_confirmed_at for c in checks] == [None, None]
    run(go())


@PENDING
def test_a_change_that_gives_no_assumed_leaves_none(db_url: str) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            first = await set_errand(w, asked())
            await change(w, {"id": first, "what": WHAT + " Before Friday."})
            (check,) = await w.wakes.errand_checks(w.home, w.alana, first)
            assert check.reminder.assumed == () and check.assumed_confirmed_at is None
            assert not await w.wakes.confirm_assumed(w.home, w.alana, first)
    run(go())


@pytest.mark.parametrize("over", [
    {"assumed": [NEXT_WEEK, USUAL, NEXT_WEEK, USUAL]},
    {"assumed": [{"said": "next week"}]},
    {"assumed": "next week"},
])
def test_a_change_with_assumed_out_of_shape_is_refused_and_changes_nothing(db_url: str, over: dict[str, object]) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            first = await set_errand(w, asked())
            got = await ReminderTools(w.home, w.alana, private=True).call(ToolCall("c2", "change_reminder", {"id": first, **over}))
            assert got.is_error and "assumed" in got.content, got.content
            (check,) = await w.wakes.errand_checks(w.home, w.alana, first)
            assert len(check.reminder.assumed) == 2
    run(go())


def test_assumed_on_a_change_to_a_plain_reminder_is_refused(db_url: str) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            plain = await set_errand(w, {"for": "Alana", "at": soon(), "what": WHAT})
            got = await ReminderTools(w.home, w.alana, private=True).call(
                ToolCall("c2", "change_reminder", {"id": plain, "assumed": [NEXT_WEEK]}))
            assert got.is_error and "assumed" in got.content, got.content
    run(go())


@PENDING
def test_the_card_shows_the_live_checks_reading_and_wording_and_confirms_that(route_world: RouteWorld, client: TestClient) -> None:
    first = an_errand(route_world, route_world.alana)
    assert confirm(client, first).status_code == 200

    async def correct() -> None:
        async with store(route_world.url) as wakes:
            live = await next_check(wakes, route_world, first)
            assert await wakes.edit(route_world.home, route_world.alana, live.id, replace(
                live.reminder, brief="Book Iris in the week after next", assumed=(Assumed("next week", "Mon 7 – Fri 11 Dec"),)))
    asyncio.run(correct())
    corrected = card(client, first)
    assert [(a.said, a.taken_as) for a in corrected.assumed] == [("next week", "Mon 7 – Fri 11 Dec")]
    assert corrected.assumed_confirmed_at is None and corrected.understood == "Book Iris in the week after next"
    assert confirm(client, first).status_code == 200
    assert card(client, first).assumed_confirmed_at is not None


@PENDING
def test_confirming_after_a_change_that_left_none_is_nothing_assumed(route_world: RouteWorld, client: TestClient) -> None:
    first = an_errand(route_world, route_world.alana)

    async def wipe() -> None:
        async with store(route_world.url) as wakes:
            live = await next_check(wakes, route_world, first)
            assert await wakes.edit(route_world.home, route_world.alana, live.id, replace(live.reminder, assumed=()))
    asyncio.run(wipe())
    r = confirm(client, first)
    assert r.status_code == 409 and r.json()["code"] == "nothing_assumed"
