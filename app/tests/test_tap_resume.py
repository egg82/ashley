"""A tap whose runner stops partway is finished by another (`channels.resume`): a no stopped before the proposal is
taken is carried through, one stopped after it records nothing about it, and a reminder agreed to is never scheduled
twice."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from agree_support import HELD, World, world
from ashley import services
from ashley.channels import resume
from ashley.channels.agree import agree
from ashley.channels.inflight import Saved
from ashley.channels.model import Inbound
from ashley.senses.postgres_proposals import PostgresProposals
from ashley.senses.postgres_wakes import PostgresWakes
from ashley.senses.proposal_payloads import HeldCalls, Payload, ReminderSchedule
from ashley.senses.wakes import Reminder, Wakes
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, run, scalar

KINDS = ("held", "reminder")
BRIEF = "Open the vents"


def payload(w: World, kind: str) -> Payload:
    if kind == "held":
        return HeldCalls(HELD[:1])
    return ReminderSchedule(Reminder(w.home, w.alana, w.alana, BRIEF, datetime.now(UTC) + timedelta(days=1), None,
                                     tools=("house_do",)))


async def stopped_at(patch: pytest.MonkeyPatch, owner: type, name: str, w: World, tapped: Inbound) -> None:
    """A tap whose runner is killed the moment it reaches `owner.name`, its claim then lapsed."""
    reached = asyncio.Event()

    async def hang(*_: object, **__: object) -> None:
        reached.set()
        await asyncio.sleep(3600)

    patch.setattr(owner, name, hang)
    tapping = asyncio.create_task(agree(tapped))
    await asyncio.wait_for(reached.wait(), 10)
    tapping.cancel()
    with pytest.raises(asyncio.CancelledError):
        await tapping
    patch.undo()
    scalar(w.url, "WITH u AS (UPDATE turn_work SET claimed_until = clock_timestamp() - interval '1 second' "
                  "RETURNING 1) SELECT count(*) FROM u")


def left(url: str) -> tuple[int, int]:
    """How many proposals wait, and how much work is unfinished."""
    return scalar(url, "SELECT count(*) FROM proposals"), scalar(url, "SELECT count(*) FROM turn_work")


def said(url: str) -> list[Any]:
    """Every turn as [author, text, agreed], oldest first."""
    return list(scalar(url, "SELECT json_agg(json_build_array(author, text, agreed) ORDER BY id) FROM turns"))


async def reminders(w: World) -> list[str]:
    return [s.reminder.brief for s in await services.get(Wakes).reminders(w.home, w.alana)]


@pytest.mark.parametrize("kind", KINDS)
def test_a_no_stopped_before_the_proposal_is_taken_is_dropped_and_recorded_by_the_successor(
        db_url: str, monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            services.register(Wakes, PostgresWakes(w.db))
            proposal = await w.propose(payload(w, kind))
            await stopped_at(monkeypatch, PostgresProposals, "take_by_id", w, w.no(proposal))
            assert left(db_url) == (1, 1)
            assert await resume.sweep() == 1
            assert left(db_url) == (0, 0)
            assert said(db_url)[-1][:2] == ["person", "No thanks."]
            assert [c["status"] for c in said(db_url)[-1][2]["calls"]] == ["declined"]
            assert said(db_url)[-1][2]["interrupted"] is False
            assert w.tools.ran == [] and await reminders(w) == [] and w.model.prompts == []
    run(go())


@pytest.mark.parametrize("kind", KINDS)
def test_a_no_stopped_after_the_take_runs_nothing_and_leaves_the_turn_with_no_outcome(
        db_url: str, monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            services.register(Wakes, PostgresWakes(w.db))
            proposal = await w.propose(payload(w, kind))
            await stopped_at(monkeypatch, Saved, "agreed", w, w.no(proposal))
            assert left(db_url) == (0, 1)
            assert await resume.sweep() == 1
            assert left(db_url) == (0, 0)
            assert said(db_url) == [["person", "could you", None], ["person", "No thanks.", None]]
            assert w.tools.ran == [] and await reminders(w) == [] and w.model.prompts == []
    run(go())


def test_an_agreed_reminder_stopped_once_scheduled_is_recorded_interrupted_and_not_scheduled_again(
        db_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            services.register(Wakes, PostgresWakes(w.db))
            proposal = await w.propose(payload(w, "reminder"))
            await stopped_at(monkeypatch, Saved, "ran", w, w.tap(proposal))
            assert await reminders(w) == [BRIEF] and left(db_url) == (0, 1)
            assert await resume.sweep() == 1
            assert await reminders(w) == [BRIEF] and left(db_url) == (0, 0)
            assert said(db_url)[-1] == ["person", "Agreed.", {"calls": [], "interrupted": True}]
            assert w.model.prompts == []
    run(go())
