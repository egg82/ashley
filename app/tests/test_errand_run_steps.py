"""What a one-shot errand's run changes is recorded as hers, with the errand as its cause (#141), the way an open-ended
errand's check records its changes: in `outside_actions`, under the person turn that asked, for its asker, so the
errand's card lists each change with its Undo. Once a read has carried outside words, a change is still refused."""

import asyncio

import pytest
from ashley import services
from ashley.inference.model import ToolSpec
from ashley.senses.outside_record import Cause, OutsideRecord
from ashley.tools.tools import Catalogue
from contract.turns_support import ALANA, SPEC, asks
from errand_job_support import World, reply, world as world
from outside_record_support import MemoryRecord

ADD = ToolSpec("list_add", "Add to a list", {"type": "object", "properties": {}}, tier="runs", label="Added to a list")


@pytest.fixture
def record(world: World) -> MemoryRecord:
    made = MemoryRecord()
    services.register(OutsideRecord, made)
    world.tools.on_offer = Catalogue((SPEC, ADD), "use the list tool", ())
    return made


@pytest.mark.xfail(strict=True, reason="an errand's run records no cause yet (#141)")
def test_a_change_the_run_makes_is_recorded_for_the_asker_with_the_errand_as_its_cause(
        world: World, record: MemoryRecord) -> None:
    world.owe(7)
    world.inference.script = [asks("list_add"), reply()]
    asyncio.run(world.job().tick())
    [done] = record.actions
    assert (done.cause, done.person_id, done.tool) == (Cause("errand", 7), ALANA.id, "list_add")
    assert (done.conversation_id, done.turn_id) == (world.conversation_id, world.turn_id)


def test_a_change_after_a_read_of_outside_words_is_refused_and_records_nothing(world: World, record: MemoryRecord) -> None:
    world.owe(7)
    world.inference.script = [asks("lights"), asks("list_add", round_=1), reply()]
    asyncio.run(world.job().tick())
    assert [c.name for c in world.tools.called] == ["lights"] and record.actions == []
