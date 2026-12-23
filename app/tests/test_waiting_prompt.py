"""What is waiting for the person's OK is in her prompt when the turn may answer it: one line per held proposal of
theirs, as code wrote it, read only when `carry_out` is offered; nothing otherwise."""

import asyncio
from collections.abc import Generator
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest

from ashley import services
from ashley.channels import waiting
from ashley.channels.model import Inbound
from ashley.channels.speaker import Who
from ashley.inference.model import ToolSpec
from ashley.persona import facts
from ashley.persona.persona import Context, system
from ashley.senses.proposal_payloads import HeldCall, HeldCalls, HouseChange, Payload, Topic
from ashley.senses.proposals import Proposal, Proposals
from ashley.home_assistant.change import Change
from ashley.tools.outside import CARRY_OUT
from ashley.tools.tools import Catalogue
from test_aloud_offer_prompt import ALANA, CONTEXT, HOME

NOW = datetime.now(UTC)
HELD = Proposal(1, ALANA.id, 3, 10, NOW, HeldCalls((HeldCall("lamp", {}, "Turn on the porch light"),
                                                     HeldCall("mail_send", {}, "Send the reply to Sam"))), 21)
HOUSE = Proposal(1, ALANA.id, 3, 10, NOW, HouseChange(Change("delete", "automation", "a1", {}, ()), "Remove it"), 22)
OTHER_HOUSEHOLD = replace(HELD, household_id=2, id=23)


class Listed(Proposals):
    """Answers `of` from `rows` and counts the reads; nothing else is used."""

    def __init__(self, *rows: Proposal[Any]) -> None:
        self.rows, self.reads = rows, 0

    async def of(self, made_by: int) -> tuple[Proposal[Payload], ...]:
        self.reads += 1
        return tuple(r for r in self.rows if r.made_by == made_by)

    async def propose[P: Payload](self, proposal: Proposal[P], ttl_s: float) -> int:
        raise AssertionError("not used")

    async def pending[P: Payload](self, made_by: int, conversation_id: int, topic: Topic[P]) -> Proposal[P] | None:
        raise AssertionError("not used")

    async def take[P: Payload](self, made_by: int, conversation_id: int, topic: Topic[P], turn_id: int,
                               ttl_s: float, *, declined: bool = False) -> Proposal[P]:
        raise AssertionError("not used")

    async def resurface(self, proposal: Proposal[Payload], conversation_id: int, turn_id: int) -> bool:
        raise AssertionError("not used")

    async def retire(self, proposal: Proposal[Payload]) -> bool:
        raise AssertionError("not used")

    async def find[P: Payload](self, proposal_id: int, topic: Topic[P]) -> Proposal[P] | None:
        raise AssertionError("not used")

    async def take_by_id[P: Payload](self, proposal_id: int, topic: Topic[P], made_by: int, turn_id: int,
                                     ttl_s: float, *, declined: bool = False) -> Proposal[P]:
        raise AssertionError("not used")


INBOUND = Inbound(1, "person:1:web", "yes do it", "chat", "text", "owner", ALANA.id, False, None, "web", taint=None)
WHO = Who(HOME, ALANA, None)
OFFERED = Catalogue((ToolSpec(CARRY_OUT, "d", {}, outside=False, agrees=True),), None)


@pytest.fixture
def listed() -> Generator[Listed]:
    store = Listed(HELD, HOUSE, OTHER_HOUSEHOLD)
    services.register(Proposals, store)
    yield store
    services.unregister(Proposals)


def test_a_held_proposal_is_one_line_of_its_summaries_when_carry_out_is_offered(listed: Listed) -> None:
    got = asyncio.run(waiting.lines(INBOUND, WHO, OFFERED))
    assert got == ("Turn on the porch light; Send the reply to Sam",)


def test_nothing_is_read_when_carry_out_is_not_offered(listed: Listed) -> None:
    assert asyncio.run(waiting.lines(INBOUND, WHO, Catalogue((), None))) == ()
    assert asyncio.run(waiting.lines(INBOUND, WHO, None)) == ()
    assert listed.reads == 0


def test_the_prompt_carries_each_line_in_the_moment_layer_and_none_when_empty() -> None:
    def moment(context: Context) -> str:
        return system("chat", context)["default"].moment

    text = moment(replace(CONTEXT, waiting=("Turn on the porch light",)))
    assert f"{facts.WAITING_LINE}Turn on the porch light" in text
    assert facts.WAITING.format(name="Alana") in text
    assert facts.WAITING_LINE not in moment(CONTEXT)
    assert "porch" not in system("chat", replace(CONTEXT, waiting=("Turn on the porch light",)))["default"].stable


def test_on_a_shared_device_the_lines_name_each_call_by_its_label_and_never_its_summary() -> None:
    labelled = Proposal(1, ALANA.id, 3, 10, NOW, HeldCalls((HeldCall("lamp", {}, "Turn on the porch light", "", "Switch a light"),
                                                           HeldCall("mail_send", {}, "Send the reply to Sam"))), 24)
    services.register(Proposals, Listed(labelled))
    try:
        satellite = Inbound(1, "device:3", "what's waiting", "command", "spoken", "household", None, True, "kitchen",
                            "voice", heard_as=ALANA.id, taint=None)
        got = asyncio.run(waiting.lines(satellite, WHO, OFFERED))
    finally:
        services.unregister(Proposals)
    assert got == ("Switch a light; Made a change",)
    assert "porch" not in got[0] and "Sam" not in got[0]
