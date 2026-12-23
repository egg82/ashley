"""A slow ask (`ashley.tools.look_into`): an errand that starts at once, reads only, and whose last words are held for her
next reply to the person who asked, told once. Run through the `wakes` runner and the real turn loop."""

import asyncio
import json
from collections.abc import AsyncGenerator, Mapping
from contextlib import asynccontextmanager
from dataclasses import replace
from functools import partial
from typing import Any
from uuid import uuid4

import pytest
from ashley import services
from ashley.channels import resume
from ashley.channels.checkpoint import Checkpoint, dumps, loads
from ashley.channels.inflight_config import CONFIG as INFLIGHT
from ashley.channels.respond import respond
from ashley.channels.owed import GAVE_UP
from ashley.channels.storing import NOTHING
from ashley.channels.tool_loop import Progress
from ashley.channels.wake import reminder_turn, runner
from ashley.conversations.model import Kind
from ashley.db.pool import PoolDatabase
from ashley.errands.errands import Errands
from ashley.errands.postgres import PostgresErrands
from ashley.inference.inference import Inference, InferenceRefused
from ashley.inference.model import SystemPrompt, ToolCall
from ashley.inference.reply import Reply
from ashley.persona import persona
from ashley.referee.postgres_lease import PostgresLease
from ashley.senses.wakes import Reminder
from ashley.tools.look_into import CONFIG, LOOK_INTO, LookIntoTools
from contract.conversations_support import run, scalar
from contract.lease_support import wait_until
from contract.test_inflight_resume import CLAIM_S, HANG, ScriptedInference, World
from rb_support import now, stack
from test_errand_checks_run import Tagged, bring_due, check_again, held_by, next_checks

FOUND = Reply(spoken="Three fit.", text="Three fit; the second is cheapest.")
SILENT = Reply(spoken="", text="", says="none")
SOON = Reply(spoken="Still looking.", text="Still looking.")


@asynccontextmanager
async def errands(url: str) -> AsyncGenerator[PostgresErrands]:
    db = PoolDatabase(url, connect_timeout_s=5.0)
    await db.open()
    try:
        store = PostgresErrands(db)
        services.register(Errands, store)
        yield store
    finally:
        await db.close()


async def untold(url: str, who: int) -> list[str]:
    async with errands(url) as store:
        return [d.result for d in await store.untold(who, 5)]


def look(s: Any) -> Reminder:
    return Reminder(s.house, s.alana, s.alana, "compare the three", now(), None, route="next_reply",
                    ends_at=now().replace(year=now().year + 1))


async def start(s: Any, what: str = "compare the three") -> Any:
    return await LookIntoTools(s.house, s.alana, (1, 1)).call(ToolCall("c", LOOK_INTO, {"what": what}))


def test_a_look_starts_at_once_and_its_last_words_alone_are_held_and_sent_nowhere(world: World) -> None:
    world.first.inference.script = [check_again(5, "two read"), SOON, FOUND]

    async def go() -> None:
        async with stack(world) as s:
            await s.wakes.schedule(look(s))
            assert await runner.sweep() == 1
            assert await untold(world.url, s.alana) == []
            bring_due(world.url)
            assert await runner.sweep() == 1
            assert await untold(world.url, s.alana) == [FOUND.text]
            assert await s.pushes() == []
            assert scalar(world.url, "SELECT count(*) FROM wakes WHERE delivery IS NOT NULL") == 0

    run(go())


@pytest.mark.changes("look_into")
def test_the_tool_starts_a_reads_only_look_due_now_and_refuses_past_the_most_at_once(world: World) -> None:
    async def go() -> None:
        async with stack(world) as s:
            for n in range(CONFIG.max_running):
                got = await start(s, f"thing {n}")
                assert not got.is_error and got.changed and got.shown[0].kind == "errand"
            assert (await start(s, "one more")).is_error
            due = await s.wakes.due(10)
            assert len(due) == CONFIG.max_running
            assert all(d.wake.route == "next_reply" and d.wake.tools is None and d.wake.ends_at for d in due)

    run(go())


def test_a_look_that_ends_with_no_words_is_told_as_that(world: World) -> None:
    world.first.inference.script = [SILENT]

    async def go() -> None:
        async with stack(world) as s:
            await s.wakes.schedule(look(s))
            await runner.sweep()
            assert await untold(world.url, s.alana) == [NOTHING]

    run(go())


class Refusing(ScriptedInference):
    async def step(self, task: Any, prompt: Any, output: type[Any], *, conversation_id: int | None = None) -> Any:
        raise InferenceRefused("no")


def test_a_look_that_cannot_run_is_told_as_given_up(world: World) -> None:
    async def go() -> None:
        async with stack(world) as s:
            await s.wakes.schedule(look(s))
            services.register(Inference, Refusing())
            async with errands(world.url):
                for _ in range(runner.CONFIG.fire_attempts):
                    bring_due(world.url)
                    await runner.sweep()
            assert await untold(world.url, s.alana) == [GAVE_UP]

    run(go())


def test_a_look_whose_pods_keep_dying_is_told_as_given_up(world: World) -> None:
    world.first.inference.script = [HANG]

    async def go() -> None:
        async with stack(world) as s:
            await s.wakes.schedule(look(s))
            world.as_pod(world.first)
            task = asyncio.create_task(runner.sweep())
            await asyncio.wait_for(world.first.inference.asked.wait(), 10)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            await asyncio.sleep(CLAIM_S * 1.5)
            scalar(world.url, "WITH u AS (UPDATE turn_work SET attempts = %s RETURNING 1) SELECT count(*) FROM u",
                   (INFLIGHT.max_attempts + 1,))
            world.as_pod(world.second)
            async with errands(world.url):
                await resume.sweep()
            assert await untold(world.url, s.alana) == [GAVE_UP]

    run(go())


def test_a_look_killed_on_one_pod_is_finished_on_another_and_held_once(world: World) -> None:
    world.first.inference.script = [HANG]
    world.second.inference.script = [FOUND]

    async def go() -> None:
        async with stack(world) as s:
            await s.wakes.schedule(look(s))
            world.as_pod(world.first)
            task = asyncio.create_task(runner.sweep())
            await asyncio.wait_for(world.first.inference.asked.wait(), 10)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            await asyncio.sleep(CLAIM_S * 1.5)
            world.as_pod(world.second)
            await runner.sweep()
            await resume.sweep()
            await resume.sweep()
            assert await untold(world.url, s.alana) == [FOUND.text]

    run(go())


def test_a_cancelled_look_holds_nothing(world: World) -> None:
    world.first.inference.script = [FOUND]

    async def go() -> None:
        async with stack(world) as s:
            made = await s.wakes.schedule(look(s))
            assert await s.wakes.cancel(s.house, s.alana, made)
            await runner.sweep()
            assert await untold(world.url, s.alana) == []

    run(go())


def test_two_replies_at_once_tell_it_once_and_nobody_else_is_told(world: World) -> None:
    world.first.inference.script = [FOUND]

    async def go() -> None:
        async with stack(world) as s:
            await s.wakes.schedule(look(s))
            await runner.sweep()
            async with errands(world.url) as store:
                (held,) = await store.untold(s.alana, 5)
                assert await store.untold(s.alana + 1, 5) == () and await store.looks(s.alana + 1, None, 5) == ()
                assert await store.untold(s.alana, 5, owner_only=False) == ()
                (seen,) = await store.looks(s.alana, None, 5)
                assert seen.result == FOUND.text and seen.told_at is None
                both = await asyncio.gather(store.telling([held.id], 101, 600), store.telling([held.id], 102, 600))
                assert sorted(len(b) for b in both) == [0, 1]
                assert await store.telling([held.id], 103, 0) == {held.id}

    run(go())


def test_of_two_sites_the_one_holding_the_lease_looks_and_the_other_goes_on_when_it_is_lost(world: World) -> None:
    model = Tagged(script=[check_again(5, "PLAN-LEASED"), SOON, FOUND])
    name = f"wakes-{uuid4().hex}"

    async def go() -> None:
        async with stack(world) as s:
            services.register(Inference, model)
            await s.wakes.schedule(look(s))
            sites = {h: asyncio.create_task(PostgresLease(world.url, 0.05, h).run(name, partial(held_by, h)))
                     for h in ("a", "b")}
            await wait_until(lambda: len(next_checks(world.url)) == 1 and len(model.by) == 2 and s.unsettled() == 1)
            first = model.by[0]
            assert model.by == [first, first]
            sites[first].cancel()
            await asyncio.gather(sites[first], return_exceptions=True)
            bring_due(world.url)
            await wait_until(lambda: len(model.by) == 3 and s.unsettled() == 0)
            other = sites.pop("b" if first == "a" else "a")
            other.cancel()
            await asyncio.gather(other, return_exceptions=True)
            assert model.by[2] != first
            assert await untold(world.url, s.alana) == [FOUND.text]

    run(go())


def test_only_a_looks_checkpoint_names_the_field_a_version_before_refuses(world: World) -> None:
    async def go() -> None:
        async with stack(world) as s:
            turn = reminder_turn.inbound(1, look(s), world.who, world.who)
            for inbound in (turn, replace(turn, tells_next=False)):
                text = dumps(Checkpoint(inbound, 1, 1, None, {}, Progress((), 0, 0)))
                assert ("tells_next" in json.loads(text)["inbound"]) is inbound.tells_next
                assert loads(text).inbound.tells_next is inbound.tells_next

    run(go())


async def held_reply_dies(world: World, s: Any, monkeypatch: pytest.MonkeyPatch) -> int:
    """A look's finding given to a reply on the first pod, which dies before answering; the errand's id. Every prompt's
    system text carries what it was given to tell."""
    def built(kind: Kind, context: persona.Context) -> Mapping[str, SystemPrompt]:
        return {"default": SystemPrompt(f"tell {context.while_away}")}

    monkeypatch.setattr(persona, "system", built)
    await s.wakes.schedule(look(s))
    await runner.sweep()
    world.first.inference.script = [HANG]
    async with errands(world.url) as store:
        (held,) = await store.untold(s.alana, 5)
        world.as_pod(world.first)
        task = asyncio.create_task(respond(world.inbound()))
        await asyncio.wait_for(world.first.inference.asked.wait(), 10)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    await asyncio.sleep(CLAIM_S * 1.5)
    return held.id


def told_at(url: str, errand: int) -> Any:
    return scalar(url, "SELECT told_at FROM errands WHERE id = %s", (errand,))


def test_a_resumed_reply_marks_what_its_checkpoint_holds_told(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    world.first.inference.script = [FOUND]
    world.second.inference.script = [SOON]

    async def go() -> None:
        async with stack(world) as s:
            held = await held_reply_dies(world, s, monkeypatch)
            assert told_at(world.url, held) is None
            world.as_pod(world.second)
            async with errands(world.url):
                await resume.sweep()
            assert told_at(world.url, held) is not None

    run(go())
    (resumed,) = world.second.inference.prompts
    assert FOUND.text in repr(resumed.system)


def test_a_second_reply_is_not_given_what_a_reply_still_to_be_resumed_holds(
        world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    world.first.inference.script = [FOUND]
    world.second.inference.script = [SOON]

    async def go() -> None:
        async with stack(world) as s:
            held = await held_reply_dies(world, s, monkeypatch)
            world.as_pod(world.second)
            async with errands(world.url):
                await respond(replace(world.inbound(), thread="another", text="and the other thing"))
            assert told_at(world.url, held) is None

    run(go())
    (second,) = world.second.inference.prompts
    assert FOUND.text not in repr(second.system)
