"""A turn of a person's that is running on one pod while an admin on another removes them starts no further change, says
nothing, and is taken up by nobody; and work cannot begin behind the removal's back."""

import asyncio
from dataclasses import dataclass, field
from typing import Any

import pytest
from ashley import services
from ashley.channels.respond import respond
from ashley.conversations.inflight import InFlight
from ashley.conversations.conversations import Conversations
from ashley.conversations.model import NewTurn
from ashley.inference.model import Prompt, Task
from conversations_support import blocked_backend, holding, person, run, scalar
from removal_support import pod
from test_inflight_resume import DONE, ScriptedInference, World, database, sweep, switch_on
from test_inflight_resume import system as system, world as world


@dataclass
class RemovedBetween(ScriptedInference):
    """Removes `person` from another pod while the turn waits on its first step, which then asks for a change."""

    world: World | None = None
    person: int = 0
    by: int = 0
    outcomes: list[object] = field(default_factory=list[object])

    async def step(self, task: Task, prompt: Prompt, output: type[Any], *, conversation_id: int | None = None) -> Any:
        if self.world is not None and not self.prompts:
            async with pod(self.world.url) as removal:
                self.outcomes.append(await removal.remove(self.world.who.household_id, self.person, self.by))
        return await super().step(task, prompt, output, conversation_id=conversation_id)


def admin(world: World) -> int:
    made = person(world.url, world.who.household_id, "Admin")
    scalar(world.url, "UPDATE people SET admin = true WHERE id = %s RETURNING id", (made,))
    return made


@pytest.mark.parametrize("theirs", [True, False])
def test_a_turn_mid_loop_starts_no_change_once_its_person_is_removed(world: World, theirs: bool) -> None:
    by = admin(world)
    gone = world.who.id if theirs else person(world.url, world.who.household_id, "Other")
    world.first.inference = RemovedBetween([switch_on("c1"), DONE], world=world, person=gone, by=by)

    async def go() -> None:
        async with database(world):
            world.as_pod(world.first)
            before = asyncio.all_tasks()
            await asyncio.gather(respond(world.inbound()), return_exceptions=True)
            finishing = asyncio.all_tasks() - before
            if finishing:
                await asyncio.wait(finishing, timeout=3)
            world.as_pod(world.second)
            assert await sweep() == 0

    run(go())
    assert [c.id for c in world.first.tools.ran] == ([] if theirs else ["c1"])
    assert world.hers() == ([] if theirs else [DONE.text])
    assert scalar(world.url, "SELECT count(*) FROM turn_work") == 0


def test_work_begun_while_the_removal_commits_waits_and_is_refused(world: World) -> None:
    async def go() -> None:
        async with database(world):
            talk = await services.get(Conversations).for_thread(world.who.household_id, "t", "chat", [world.who.id])
            said = await services.get(Conversations).add_turn(talk.id, NewTurn("person", "x", world.who.id))
            async with holding(world.url, "UPDATE people SET removed_at = now() WHERE id = %s", (world.who.id,)) as removing:
                beginning = asyncio.create_task(services.get(InFlight).begin(talk.id, said.id, "{}"))
                await blocked_backend(world.url)
                await removing.commit()
                with pytest.raises(ValueError, match="removed"):
                    await beginning

    run(go())
    assert scalar(world.url, "SELECT count(*) FROM turn_work") == 0
