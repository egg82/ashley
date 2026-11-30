"""What she assumed when she set an open-ended errand (`remind`'s `assumed`, `Reminder.assumed`): each vague part of the
ask as the person said it and as she took it, kept on every check of the errand, refused on anything that is not an
errand, carried through a proposal until it is agreed, and confirmed by the errand's own person alone
(`Wakes.confirm_assumed`), on every check it has and every one it sets after."""

import json
from datetime import UTC, datetime, timedelta
import pytest
from ashley.inference.model import ToolCall
from ashley.senses.proposal_payloads import REMINDERS, ReminderSchedule, encode
from ashley.senses.assumed import Assumed
from ashley.senses.wakes import Reminder
from ashley.tools import reminder_specs
from ashley.tools.reminders import ReminderTools
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, run
from test_reminder_tools import WHAT, World, body, soon, world

NEXT_WEEK = {"said": "next week", "taken_as": "Mon 30 Nov – Fri 4 Dec"}
USUAL = {"said": "the usual practice", "taken_as": "Riverside Dental"}


def asked(**over: object) -> dict[str, object]:
    return {"for": "Alana", "at": soon(), "what": WHAT, "errand_hours": 20, "assumed": [NEXT_WEEK, USUAL], **over}


async def set_errand(w: World, args: dict[str, object]) -> int:
    got = await ReminderTools(w.home, w.alana, private=True).call(ToolCall("c1", "remind", args))
    assert not got.is_error, got.content
    made = body(got.content)["id"]
    assert isinstance(made, int)
    return made


async def later(w: World, first: int, hours: int) -> datetime:
    """`hours` after the errand's first check falls due, inside its 20 hours."""
    (found,) = [s for s in await w.wakes.reminders(w.home, w.alana) if s.id == first]
    return found.reminder.due_at + timedelta(hours=hours)


def pairs(reminder: Reminder) -> list[tuple[str, str]]:
    return [(a.said, a.taken_as) for a in reminder.assumed]


def test_remind_offers_assumed_as_a_short_list_of_said_and_taken_as() -> None:
    schema = json.loads(json.dumps(reminder_specs.remind(["Alana"]).parameters))
    prop = schema["properties"]["assumed"]
    assert prop["type"] == "array" and prop["maxItems"] == 3
    assert prop["items"]["required"] == ["said", "taken_as"]
    assert len(prop["description"]) <= 160


def test_an_errand_keeps_what_she_assumed_on_every_check(db_url: str) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            first = await set_errand(w, asked())
            second = await w.wakes.follow_up(w.home, first, await later(w, first, 2), "asked both")
            assert second is not None
            listed = {s.id: pairs(s.reminder) for s in await w.wakes.reminders(w.home, w.alana)}
            want = [("next week", "Mon 30 Nov – Fri 4 Dec"), ("the usual practice", "Riverside Dental")]
            assert listed == {first: want, second: want}
            checks = await w.wakes.errand_checks(w.home, w.alana, first)
            assert [pairs(c.reminder) for c in checks] == [want, want]
            assert [c.assumed_confirmed_at for c in checks] == [None, None]
    run(go())


def test_an_errand_that_assumed_nothing_keeps_an_empty_list(db_url: str) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            first = await set_errand(w, asked(assumed=[]))
            plain = await set_errand(w, {"for": "Alana", "at": soon(), "what": WHAT, "errand_hours": 4})
            assert {s.id: s.reminder.assumed for s in await w.wakes.reminders(w.home, w.alana)} == {first: (), plain: ()}
    run(go())


@pytest.mark.parametrize("args", [
    {"for": "Alana", "at": "2030-01-01T09:00", "what": WHAT, "assumed": [NEXT_WEEK]},
    asked(assumed=[NEXT_WEEK, USUAL, NEXT_WEEK, USUAL]),
    asked(assumed=[{"said": "", "taken_as": "Mon 30 Nov"}]),
    asked(assumed=[{"said": "next week", "taken_as": "x" * 121}]),
    asked(assumed=[{"said": "x" * 81, "taken_as": "Mon 30 Nov"}]),
    asked(assumed=[{"said": "next week"}]),
    asked(assumed=[{"said": "next week", "taken_as": "Mon", "why": "guess"}]),
    asked(assumed=["next week"]),
    asked(assumed="next week"),
])
def test_assumed_off_an_errand_or_out_of_shape_is_refused_and_stores_nothing(db_url: str, args: dict[str, object]) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            got = await ReminderTools(w.home, w.alana, private=True).call(ToolCall("c1", "remind", args))
            assert got.is_error and "assumed" in got.content, got.content
            assert await w.wakes.reminders(w.home, w.alana) == ()
    run(go())


def test_a_proposed_errand_carries_what_she_assumed_until_it_is_agreed() -> None:
    due = datetime.now(UTC) + timedelta(days=1)
    r = Reminder(1, 2, 2, WHAT, due, None, ends_at=due + timedelta(hours=8),
                 assumed=(Assumed("next week", "Mon 30 Nov – Fri 4 Dec"),))
    _, stored = encode(ReminderSchedule(r))
    assert REMINDERS.decode(json.loads(json.dumps(stored))) == ReminderSchedule(r)


def test_confirming_marks_every_check_and_the_next_check_keeps_it(db_url: str) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            first = await set_errand(w, asked())
            second = await w.wakes.follow_up(w.home, first, await later(w, first, 2), "p")
            assert second is not None
            assert await w.wakes.confirm_assumed(w.home, w.alana, first)
            third = await w.wakes.follow_up(w.home, second, await later(w, first, 4), "q")
            assert third is not None
            checks = await w.wakes.errand_checks(w.home, w.alana, first)
            stamps = [c.assumed_confirmed_at for c in checks]
            assert [c.id for c in checks] == [first, second, third] and None not in stamps and len(set(stamps)) == 1
            assert await w.wakes.confirm_assumed(w.home, w.alana, first)
            assert {c.assumed_confirmed_at for c in await w.wakes.errand_checks(w.home, w.alana, first)} == set(stamps)
    run(go())


def test_only_its_own_person_confirms_and_an_errand_that_assumed_nothing_has_nothing_to_confirm(db_url: str) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            first = await set_errand(w, asked())
            plain = await set_errand(w, asked(assumed=[]))
            assert not await w.wakes.confirm_assumed(w.home, w.sam, first)
            assert not await w.wakes.confirm_assumed(w.home + 1, w.alana, first)
            assert not await w.wakes.confirm_assumed(w.home, w.alana, plain)
            assert [c.assumed_confirmed_at for c in await w.wakes.errand_checks(w.home, w.alana, first)] == [None]
    run(go())
