"""The turn that made a reminder or watch (`made_in`) is kept for every one, tainted or not, so an errand's card can show
the words that asked for it (#141). Keeping it never makes an untainted turn read as tainted: `taint` alone decides
whether a turn it wakes is judged."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from action_judge_blind.action_judge_blind_support import Judged, free_text_source, prompt_call, run_judged, says
from ashley.channels.wake import reminder_turn, watch_turn
from ashley.inference.model import ToolCall
from ashley.people.model import Person
from ashley.tools import tainted
from ashley.criteria.record import Change
from ashley.senses.wakes import WatchWake
from ashley.watches.rows import changed_wake
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from taint_tiers_blind.taint_tiers_blind_support import reminder_tools, scalar, watch_tools
from watch_job_support import NOW
from watch_session_support import SESSION

ASKING = "see what you can do to help me wake up"
DENVER = ZoneInfo("America/Denver")


def watch_wake() -> WatchWake:
    before, after = {"status": "working", "seq": 1001}, {"status": "done", "seq": 1002}
    return WatchWake(1, 7, 1, "changed", changed_wake(1, NOW, False, (Change(SESSION, "changed", before, after),)))


@pytest.mark.xfail(strict=True, reason="made_in is bound only in a tainted turn (#141 step 2)")
def test_an_untainted_turn_binds_its_turn_as_made_in() -> None:
    with tainted.bound(None, (5, 3)):
        assert tainted.current() is None and tainted.made_in() == (5, 3)
    assert tainted.made_in() is None


async def fire(j: Judged, taint: str | None, inbound_text: str) -> None:
    turn = int(scalar(j.w.url, "INSERT INTO turns (conversation_id, household_id, author, text, visibility) "
                      "VALUES (%s, %s, 'household', %s, 'shared') RETURNING id", (j.w.chat, j.w.hid, inbound_text)))
    await j.w.wrap(free_text_source(), turn=turn, tainted=taint).call(prompt_call())


@pytest.mark.xfail(strict=True, reason="made_in is kept only for a tainted turn's reminder (#141 step 2)")
def test_an_untainted_turns_reminder_keeps_its_turn(db_url: str) -> None:
    async def body(j: Judged) -> None:
        asking = j.say(ASKING)
        at = (datetime.now(DENVER) + timedelta(days=1)).strftime("%Y-%m-%dT07:00")
        tools = j.w.wrap(reminder_tools(j.t, (j.w.chat, asking)), turn=asking)
        await tools.call(ToolCall("r1", "remind", {"for": "Alana", "at": at, "what": "help her wake up"}))
        [made] = await j.t.wakes.reminders(j.t.home, j.t.alana)
        assert made.reminder.taint is None and made.reminder.made_in == (j.w.chat, asking)

    run_judged(db_url, body)


def test_an_untainted_reminder_that_keeps_its_turn_wakes_a_turn_that_is_never_judged(db_url: str) -> None:
    async def body(j: Judged) -> None:
        asking = j.say(ASKING)
        at = (datetime.now(DENVER) + timedelta(days=1)).strftime("%Y-%m-%dT07:00")
        tools = j.w.wrap(reminder_tools(j.t, (j.w.chat, asking)), turn=asking)
        await tools.call(ToolCall("r1", "remind", {"for": "Alana", "at": at, "what": "help her wake up"}))
        [made] = await j.t.wakes.reminders(j.t.home, j.t.alana)
        alana = Person(j.t.alana, j.t.home, "Alana")
        woken = reminder_turn.inbound(made.id, made.reminder, alana, alana)
        assert woken.taint is None
        await fire(j, woken.taint, woken.text)
        assert j.calls == 0

    run_judged(db_url, body, [says("run")])


@pytest.mark.xfail(strict=True, reason="made_in is kept only for a tainted turn's watch (#141 step 2)")
def test_an_untainted_turns_watch_keeps_its_turn_and_wakes_an_untainted_turn(db_url: str) -> None:
    async def body(j: Judged) -> None:
        asking = j.say("watch session s1 and tell me when it is done")
        tools = j.w.wrap(watch_tools(j.t, (j.w.chat, asking)), turn=asking)
        await tools.call(ToolCall("w1", "watch", {"kind": "claude_session", "target": "s1", "brief": "the build"}))
        [row] = await j.t.watches.live(j.t.home, j.t.alana)
        assert row.taint is None
        assert watch_turn.inbound(9, row, watch_wake(), False).taint is None
        assert row.made_in == (j.w.chat, asking)

    run_judged(db_url, body)
