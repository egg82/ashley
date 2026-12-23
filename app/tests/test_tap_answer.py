"""Any waiting proposal answered by a tap (`ashley.channels.agree`), over the real stores: Agree does to each kind what a
yes in words does and No thanks drops it, once, for its own person, from a turn after the one it was proposed in; what
came of it is kept on the person's turn."""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta

import httpx2
import pytest
from agree_support import HELD, World, world
from ashley import services
from ashley.api.chat import agree_inbound, decline_inbound
from ashley.api.models import AgreeRequest
from ashley.channels.agree import AgreeRefused, AgreeUnavailable, agree
from ashley.channels.history_receipts import agreed_line
from ashley.conversations.model import AgreedCall, AgreedOutcome
from ashley.home_assistant.change import Change
from ashley.home_assistant.client import HomeAssistant
from ashley.home_assistant.homes import Home, Homes
from ashley.senses.deposit_rule import DepositRule
from ashley.senses.deposits import Deposits
from ashley.senses.postgres_deposits import PostgresDeposits
from ashley.senses.postgres_wakes import PostgresWakes
from ashley.senses.proposal_payloads import (
    REMINDERS,
    HeldCalls,
    HouseChange,
    MoneyRule,
    Payload,
    ReminderChange,
    ReminderSchedule,
    WatchSchedule,
)
from ashley.senses.proposals import ProposalRefused
from ashley.senses.wakes import Reminder, Wakes
from ashley.signin.model import SignedIn
from ashley.tools import watch_agreed
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, run, scalar
from house_double_support import MemoryHouse
from respond_support import ALANA
from test_house_change import OneHome

from ashley.inference.model import ToolCall, ToolResult

KINDS = ("held", "reminder", "change", "watch", "money", "house")


@dataclass
class Rig:
    w: World
    house: MemoryHouse
    old: int
    watched: list[WatchSchedule]

    def payload(self, kind: str) -> Payload:
        r = Reminder(self.w.home, self.w.alana, self.w.alana, "Open the vents", datetime.now(UTC) + timedelta(days=1), None,
                     tools=("house_do",))
        payloads: dict[str, Payload] = {
            "held": HeldCalls(HELD[:1]), "reminder": ReminderSchedule(r), "change": ReminderChange(r, self.old),
            "watch": WatchSchedule(replace(r, brief="the build"), "claude_session", "s1", None, None, None, None, False),
            "money": MoneyRule(r, DepositRule("a", "Checking", 500)),
            "house": HouseChange(Change("delete", "automation", "arrive", {}, ()), "delete the automation Arrival")}
        return payloads[kind]

    async def took(self) -> list[str]:
        """The kinds that took effect, one entry for each time."""
        briefs = [(s.id, s.reminder.brief) for s in await services.get(Wakes).reminders(self.w.home, self.w.alana)
                  if s.deposit is None and s.reminder.brief == "Open the vents"]
        return (["held"] * len(self.w.tools.ran) + ["watch"] * len(self.watched)
                + ["change" if i == self.old else "reminder" for i, _ in briefs]
                + ["money"] * len(await services.get(Deposits).armed())
                + ([] if "arrive" in self.house.configs_of["automation"] else ["house"]))


@asynccontextmanager
async def rig(url: str, patch: pytest.MonkeyPatch) -> AsyncGenerator[Rig]:
    async with world(url) as w:
        house = MemoryHouse(things=[])
        house.configs_of = {"automation": {"arrive": {"alias": "Arrival"}}, "helper": {}, "script": {}}
        client = HomeAssistant(httpx2.AsyncClient(base_url="http://ha.test:8123"))
        wakes = PostgresWakes(w.db)
        services.register(Wakes, wakes)
        services.register(Deposits, PostgresDeposits(w.db))
        old = await wakes.schedule(Reminder(w.home, w.alana, w.alana, "Water", datetime.now(UTC) + timedelta(days=2), None))
        watched: list[WatchSchedule] = []

        async def armed(call: ToolCall, started: float, schedule: WatchSchedule) -> ToolResult:
            watched.append(schedule)
            return ToolResult(call.id, "{}")

        patch.setattr(watch_agreed, "arm_agreed", armed)
        services.register(Homes, OneHome(Home(w.home, client, house)))
        try:
            yield Rig(w, house, old, watched)
        finally:
            services.unregister(Homes)
            await client.http.aclose()


@pytest.mark.parametrize("kind", KINDS)
def test_agree_carries_out_what_was_stored_once_even_pressed_twice_at_once(
        db_url: str, monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    async def go() -> None:
        async with rig(db_url, monkeypatch) as r:
            proposal = await r.w.propose(r.payload(kind))
            both = await asyncio.gather(*(agree(r.w.tap(proposal)) for _ in range(2)), return_exceptions=True)
            (done,) = [b for b in both if not isinstance(b, BaseException)]
            (lost,) = [b for b in both if isinstance(b, AgreeRefused)]
            assert lost.reason == "gone" and [c.status for c in done.outcome.calls] == ["ran"]
            assert await r.took() == [kind]
            with pytest.raises(AgreeRefused):
                await agree(r.w.tap(proposal))
            assert await r.took() == [kind]
    run(go())


@pytest.mark.parametrize("kind", KINDS)
def test_not_now_drops_it_does_nothing_and_tells_her(db_url: str, monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    async def go() -> None:
        async with rig(db_url, monkeypatch) as r:
            proposal = await r.w.propose(r.payload(kind))
            done = await agree(r.w.no(proposal))
            assert [c.status for c in done.outcome.calls] == ["declined"] and await r.took() == []
            assert scalar(db_url, "SELECT count(*) FROM proposals") == 0
            assert scalar(db_url, "SELECT text FROM turns WHERE agreed IS NOT NULL") == "No thanks."
            assert done.outcome.calls[0].summary in agreed_line(done.outcome) and "said no" in agreed_line(done.outcome)
            with pytest.raises(AgreeRefused) as late:
                await agree(r.w.tap(proposal))
            assert late.value.reason == "gone" and await r.took() == []
    run(go())


@pytest.mark.parametrize("kind", KINDS)
def test_another_persons_or_a_lapsed_one_is_refused_either_way(db_url: str, monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    async def go() -> None:
        async with rig(db_url, monkeypatch) as r:
            fresh = await r.w.propose(r.payload(kind))
            for tapped in (r.w.tap(fresh, r.w.sam), r.w.no(fresh, r.w.sam)):
                with pytest.raises(AgreeRefused) as theirs:
                    await agree(tapped)
                assert theirs.value.reason == "not_yours"
            old = await r.w.propose(r.payload(kind), age=timedelta(days=30))
            for tapped in (r.w.tap(old), r.w.no(old)):
                with pytest.raises(AgreeRefused) as lapsed:
                    await agree(tapped)
                assert lapsed.value.reason == "expired"
            assert await r.took() == []
    run(go())


def test_the_turn_that_proposed_it_can_never_take_it(db_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    async def go() -> None:
        async with rig(db_url, monkeypatch) as r:
            proposal = await r.w.propose(r.payload("reminder"))
            found = await r.w.proposals.find(proposal, REMINDERS)
            assert found is not None
            with pytest.raises(ProposalRefused) as same:
                await r.w.proposals.take_by_id(proposal, REMINDERS, r.w.alana, found.turn_id, 10**9)
            assert same.value.reason == "same_turn"
    run(go())


def test_a_house_that_cannot_be_changed_leaves_it_waiting(db_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    async def go() -> None:
        async with rig(db_url, monkeypatch) as r:
            proposal = await r.w.propose(r.payload("house"))
            services.register(Homes, OneHome(None))
            with pytest.raises(AgreeUnavailable):
                await agree(r.w.tap(proposal))
            assert scalar(db_url, "SELECT count(*) FROM proposals") == 1
    run(go())


def test_a_no_never_carries_the_field_that_agrees() -> None:
    signed_in, body = SignedIn(1, ALANA), AgreeRequest(proposal_id=41)
    no = decline_inbound(signed_in, body)
    assert (no.agree, no.decline) == (None, 41) and no == replace(agree_inbound(signed_in, body), agree=None, decline=41)


def test_a_declined_outcome_reads_back_as_stored() -> None:
    outcome = AgreedOutcome((AgreedCall("Water the ferns", "declined"),))
    assert AgreedOutcome.from_json(outcome.to_json()) == outcome
