"""An automation a check of an errand writes waits for the person's yes, over the real turn loop and stores: nothing
reaches the house before it, whatever the errand's tools or taint; the next check is told the answer; and an errand that
got a no, or no answer, asks no more."""

import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace

import httpx2
import pytest
from ashley import services
from ashley.api.chat import agree_inbound, decline_inbound
from ashley.api.models import AgreeRequest
from ashley.channels import board
from ashley.channels.agree import agree
from ashley.channels.wake import runner
from ashley.home_assistant.client import HomeAssistant
from ashley.home_assistant.homes import Home, Homes
from ashley.inference.model import ToolCall, ToolCalls
from ashley.senses.postgres_proposals import PostgresProposals
from ashley.senses.proposals import Proposals
from ashley.senses.wakes import Reminder
from ashley.signin.model import SignedIn
from ashley.tools import connection_of
from ashley.trust.scope import Scope
from ashley.trust.trust import StoredTrust, Trust
from contract.conversations_support import run
from contract.test_inflight_resume import World, database
from house_double_support import MemoryHouse
from rb_support import Stack, stack
from test_errand_checks_run import QUIET, bring_due, check_again, errand, seen
from test_house_change import OneHome

CONFIG = {"alias": "PLANTED-ALIAS", "triggers": [{"trigger": "time", "at": "06:50"}], "actions": [{"action": "light.turn_on"}]}


class ActsByDefault(Trust):
    """Nobody chose anything, so every kind is its shipped default."""

    async def stored(self, scope: Scope) -> StoredTrust:
        return StoredTrust(1, {})


def write(alias: str = "PLANTED-ALIAS") -> ToolCalls:
    data = json.dumps({**CONFIG, "alias": alias})
    return ToolCalls((ToolCall("w1", "house_change", {"op": "write", "kind": "automation", "data": data}),))


@dataclass
class Scene:
    s: Stack
    world: World
    house: MemoryHouse

    def written(self) -> list[object]:
        return [c.get("alias") for c in self.house.configs_of["automation"].values()]

    async def waiting(self) -> tuple[board.Pending, ...]:
        return await board.pending(self.s.house, self.s.alana)

    async def tap(self, yes: bool) -> None:
        (one,) = await self.waiting()
        body, who = AgreeRequest(proposal_id=one.id), SignedIn(1, self.world.who)
        await agree(agree_inbound(who, body) if yes else decline_inbound(who, body))

    async def check(self) -> None:
        bring_due(self.world.url)
        assert await runner.sweep() == 1

    def told(self) -> str:
        return seen(self.world.first.inference.prompts[-1])


@asynccontextmanager
async def scene(world: World, patch: pytest.MonkeyPatch) -> AsyncGenerator[Scene]:
    async def seven(port: object, household_id: int) -> int:
        return 7

    patch.setattr(connection_of, "of_port", seven)
    house = MemoryHouse(configs_of={"automation": {}, "script": {}, "helper": {}})
    async with httpx2.AsyncClient(base_url="http://ha.test:8123") as http, database(world) as db, stack(world) as s:
        services.register(Homes, OneHome(Home(s.house, HomeAssistant(http), house)))
        services.register(Trust, ActsByDefault())
        services.register(Proposals, PostgresProposals(db))
        try:
            yield Scene(s, world, house)
        finally:
            for port in (Homes, Trust, Proposals):
                services.unregister(port)


def of(at: Scene, tools: tuple[str, ...] | None, taint: str | None) -> Reminder:
    return replace(errand(at.s.house, at.s.alana), tools=tools, taint=taint)


@pytest.mark.parametrize("taint", [None, "web_search"])
@pytest.mark.parametrize("tools", [None, ("house_change",)])
def test_an_automation_a_check_writes_reaches_the_house_only_on_the_persons_yes(
        world: World, monkeypatch: pytest.MonkeyPatch, tools: tuple[str, ...] | None, taint: str | None) -> None:
    world.first.inference.script = [write(), check_again(10, "asked"), QUIET, QUIET]

    async def go() -> None:
        async with scene(world, monkeypatch) as at:
            await at.s.wakes.schedule(of(at, tools, taint))
            await at.check()
            assert at.written() == []
            (one,) = await at.waiting()
            assert "PLANTED-ALIAS" in one.summary and "06:50" in one.summary   # all of it is shown
            await at.tap(yes=True)
            assert at.written() == ["PLANTED-ALIAS"] and await at.waiting() == ()
            await at.check()
            assert "said yes" in at.told()

    run(go())


@pytest.mark.parametrize(("answer", "line"), [(False, "said no"), (None, "no answer is recorded")])
def test_without_a_yes_the_errand_goes_on_is_told_and_asks_no_more(
        world: World, monkeypatch: pytest.MonkeyPatch, answer: bool | None, line: str) -> None:
    world.first.inference.script = [write(), check_again(10, "asked"), QUIET,
                                    write("Another"), check_again(10, "still checking"), QUIET]

    async def go() -> None:
        async with scene(world, monkeypatch) as at:
            await at.s.wakes.schedule(of(at, None, None))
            await at.check()
            before = await at.waiting()
            if answer is not None:
                await at.tap(yes=answer)
            await at.check()
            assert line in at.told()
            assert at.written() == [] and at.s.unsettled() == 1   # its next check is set
            assert await at.waiting() == (before if answer is None else ())
            assert "not asked again" in at.told()

    run(go())


def test_after_a_yes_the_errand_may_ask_for_the_next_one(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    world.first.inference.script = [write(), check_again(10, "asked"), QUIET, write("Second"), QUIET]

    async def go() -> None:
        async with scene(world, monkeypatch) as at:
            await at.s.wakes.schedule(of(at, None, None))
            await at.check()
            await at.tap(yes=True)
            await at.check()
            assert at.written() == ["PLANTED-ALIAS"]
            (one,) = await at.waiting()
            assert "Second" in one.summary

    run(go())


def test_a_check_that_was_not_agreed_the_tool_can_do_nothing_else_with_it(
        world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    area = ToolCall("a1", "house_change", {"op": "create", "kind": "area", "data": '{"name": "PLANTED-AREA"}'})
    world.first.inference.script = [ToolCalls((area,)), QUIET]

    async def go() -> None:
        async with scene(world, monkeypatch) as at:
            await at.s.wakes.schedule(of(at, None, None))
            await at.check()
            assert at.house.done == [] and await at.waiting() == ()
            assert "only proposes" in at.told()

    run(go())
