"""A proposal nobody answered comes up once more (`channels.resurfaced`) and then retires with no line, over the real
`PostgresProposals`: whether it may is the row's, a yes takes it as a fresh one is, and only its own person on a turn
that reaches them alone, outside their quiet hours and focus, is told of it."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from ashley import services
from ashley.channels import resurfaced
from ashley.channels.model import Inbound
from ashley.channels.speaker import Who
from ashley.conversations.quiet import QUIET
from ashley.db.pool import PoolDatabase
from ashley.people.model import Household, Person, QuietHours
from ashley.persona import facts
from ashley.senses.deposit_rule import DepositRule
from ashley.senses.focus import Focus, FocusUnavailable
from ashley.senses.postgres_proposals import PostgresProposals
from ashley.senses.proposal_payloads import REMINDERS, MoneyRule, ReminderSchedule
from ashley.senses.proposals import Proposal, ProposalRefused, Proposals
from ashley.senses.wakes import Reminder
from contract.conversations_support import aexecute, ascalar, db_url as db_url, events, household
from contract.conversations_support import migrated_template as migrated_template, person, run
from contract.memory_support import conversation

TTL = 86400.0
RULE = DepositRule("acct-1", "Checking", 100_000, "Acme", "contains")


class Typed(Focus):
    def __init__(self) -> None:
        self.at: datetime | None = None
        self.broken = False

    async def typed_at(self, household_id: int, person_id: int) -> datetime | None:
        if self.broken:
            raise FocusUnavailable("down")
        return self.at


class World:
    def __init__(self, url: str, proposals: PostgresProposals, focus: Typed) -> None:
        self.url, self.proposals, self.focus = url, proposals, focus
        self.home = household(url)
        self.alana = Person(person(url, self.home, "Alana"), self.home, "Alana")
        self.bo = Person(person(url, self.home, "Bo"), self.home, "Bo")
        self.first, self.later = conversation(url, self.home), conversation(url, self.home)

    def reminder(self, who: Person, at: timedelta = timedelta(days=30)) -> Reminder:
        return Reminder(self.home, who.id, who.id, "water the plants", datetime.now(UTC) + at, None, None, "quiet")

    async def lapsed(self, at: timedelta = timedelta(days=30), schedule: bool = False) -> int:
        """Alana's proposal, made two days ago."""
        reminder = self.reminder(self.alana, at)
        payload = ReminderSchedule(reminder) if schedule else MoneyRule(reminder, RULE)
        return await self.proposals.propose(Proposal(
            self.home, self.alana.id, self.first, 0, datetime.now(UTC) - timedelta(days=2), payload), TTL)

    async def turn(self, who: Person | None = None, **changed: object) -> tuple[int, tuple[str, ...]]:
        """A person turn of `who` in the later conversation, and what is raised on it."""
        who = who or self.alana
        said = await ascalar(self.url, "INSERT INTO turns (conversation_id, household_id, author, speaker_id, text) "
                             "VALUES (%s, %s, 'person', %s, 'hello') RETURNING id", (self.later, self.home, who.id))
        inbound = replace(Inbound(self.home, "person:web", "hello", "chat", "text", "owner", who.id, False, None, "web",
                                  taint=None), **changed)
        zone = Household(self.home, "home", "UTC", "", (self.alana, self.bo))
        return said, await resurfaced.lines(inbound, Who(zone, who, None), (self.later, said))

    async def answered(self, said: int, text: str = "shall I?", follows: bool = False) -> None:
        await aexecute(self.url, "INSERT INTO turns (conversation_id, household_id, author, text, answers, follows) "
                       "VALUES (%s, %s, 'ashley', %s, %s, %s)", (self.later, self.home, text, said, follows))

    async def lapse_again(self) -> None:
        await aexecute(self.url, "UPDATE proposals SET resurfaced_at = resurfaced_at - interval '2 days'")

    async def rows(self) -> int:
        return await ascalar(self.url, "SELECT count(*) FROM proposals")


def scenario(url: str, body: Callable[[World], Awaitable[None]]) -> None:
    async def go() -> None:
        db = PoolDatabase(url, connect_timeout_s=5.0)
        await db.open()
        proposals, focus = PostgresProposals(db), Typed()
        services.register(Proposals, proposals)
        services.register(Focus, focus)
        try:
            await body(World(url, proposals, focus))
        finally:
            services.unregister(Proposals)
            services.unregister(Focus)
            await db.close()

    run(go())


def test_it_comes_up_once_and_a_second_lapse_retires_it_with_no_line(
        db_url: str, caplog: pytest.LogCaptureFixture) -> None:
    async def body(world: World) -> None:
        caplog.set_level("INFO")
        made = await world.lapsed()
        said, lines = await world.turn()
        assert len(lines) == 1 and "Checking" in lines[0]
        assert (await world.turn())[1] == ()
        await world.answered(said)
        assert (await world.turn())[1] == ()
        await world.lapse_again()
        assert (await world.turn())[1] == ()
        assert await world.rows() == 0
        logged = {r.getMessage(): vars(r).get("fields", {}) for r in caplog.records}
        assert logged["proposal.resurfaced"] == {"proposal": made, "topic": "reminder", "conversation": world.later,
                                                 "turn": said}
        assert logged["proposal.retired"] == {"proposal": made, "topic": "reminder"}

    scenario(db_url, body)


@pytest.mark.parametrize("answer", [None, (QUIET, False), ("let me check", True)])
def test_a_turn_that_never_said_it_leaves_the_second_chance(db_url: str, answer: tuple[str, bool] | None) -> None:
    async def body(world: World) -> None:
        await world.lapsed()
        said, _ = await world.turn()
        if answer is not None:
            await world.answered(said, *answer)
        await world.lapse_again()
        assert len((await world.turn())[1]) == 1

    scenario(db_url, body)


def test_the_store_itself_refuses_one_that_had_its_second_chance(db_url: str) -> None:
    async def body(world: World) -> None:
        await world.lapsed()
        said, _ = await world.turn()
        await world.answered(said)
        await world.lapse_again()
        (row,) = await world.proposals.of(world.alana.id)
        assert not await world.proposals.resurface(row, world.later, said + 1)

    scenario(db_url, body)


def test_two_turns_at_once_raise_it_once(db_url: str) -> None:
    async def body(world: World) -> None:
        await world.lapsed()
        (row,) = await world.proposals.of(world.alana.id)
        other = PoolDatabase(world.url, connect_timeout_s=5.0)
        await other.open()
        try:
            won = await asyncio.gather(world.proposals.resurface(row, world.later, 10),
                                       PostgresProposals(other).resurface(row, world.later, 11))
        finally:
            await other.close()
        assert sorted(won) == [False, True]

    scenario(db_url, body)


def test_quiet_hours_and_focus_hold_it_until_they_end(db_url: str) -> None:
    async def body(world: World) -> None:
        await world.lapsed()
        hour = datetime.now(UTC).hour
        asleep = replace(world.alana, quiet=QuietHours(hour, (hour + 2) % 24, "UTC"))
        assert (await world.turn(asleep))[1] == ()
        world.focus.at = datetime.now(UTC)
        assert (await world.turn())[1] == ()
        world.focus.at, world.focus.broken = None, True
        assert (await world.turn())[1] == ()
        world.focus.broken = False
        assert len((await world.turn())[1]) == 1

    scenario(db_url, body)


def test_a_yes_from_a_later_turn_takes_it_as_a_fresh_one(db_url: str) -> None:
    async def body(world: World) -> None:
        await world.lapsed()
        said, _ = await world.turn()
        with pytest.raises(ProposalRefused, match="same_turn"):
            await world.proposals.take(world.alana.id, world.later, REMINDERS, said, TTL)
        taken = await world.proposals.take(world.alana.id, world.later, REMINDERS, said + 1, TTL)
        assert isinstance(taken.payload, MoneyRule) and taken.payload.rule == RULE
        assert await world.rows() == 0

    scenario(db_url, body)


def test_only_its_person_on_a_turn_that_reaches_them_alone_is_told(db_url: str) -> None:
    async def body(world: World) -> None:
        await world.lapsed()
        assert (await world.turn(world.bo))[1] == ()
        assert (await world.turn(audience="household", shared=True))[1] == ()
        assert (await world.turn(taint="stranger"))[1] == ()
        assert (await world.turn(eval=True))[1] == ()
        assert len((await world.turn())[1]) == 1

    scenario(db_url, body)


def test_a_reminder_whose_time_has_come_retires_with_no_line(db_url: str) -> None:
    async def body(world: World) -> None:
        await world.lapsed(at=timedelta(hours=-1), schedule=True)
        assert (await world.turn())[1] == ()
        assert await world.rows() == 0

    scenario(db_url, body)


def test_a_newer_proposal_in_the_conversation_is_not_displaced(db_url: str) -> None:
    async def body(world: World) -> None:
        await world.lapsed()
        await world.proposals.propose(Proposal(world.home, world.alana.id, world.later, 1, datetime.now(UTC),
                                               MoneyRule(world.reminder(world.alana), RULE)), TTL)
        assert (await world.turn())[1] == ()

    scenario(db_url, body)


def test_another_proposal_of_the_topic_leaves_a_lapsed_one_to_be_raised(db_url: str) -> None:
    async def body(world: World) -> None:
        await world.lapsed()
        await world.proposals.propose(Proposal(world.home, world.bo.id, world.later, 1, datetime.now(UTC),
                                               MoneyRule(world.reminder(world.bo), RULE)), TTL)
        assert await world.rows() == 2

    scenario(db_url, body)


def test_proposing_retires_a_used_one_and_keeps_one_never_said(db_url: str) -> None:
    async def body(world: World) -> None:
        def anothers() -> Proposal[MoneyRule]:
            return Proposal(world.home, world.bo.id, world.first, 1, datetime.now(UTC),
                            MoneyRule(world.reminder(world.bo), RULE))

        await world.lapsed()
        said, _ = await world.turn()
        await world.lapse_again()
        await world.proposals.propose(anothers(), TTL)
        assert await world.rows() == 2
        await world.answered(said)
        await world.proposals.propose(anothers(), TTL)
        assert await world.rows() == 1

    scenario(db_url, body)


def test_the_prompt_names_each_and_is_nothing_when_there_are_none() -> None:
    alana = Person(1, 1, "Alana")
    text = facts.resurfaced(("water the plants",), alana)
    assert text is not None and "Alana" in text and text.endswith("Proposed and unanswered: water the plants")
    assert facts.resurfaced((), alana) is None
