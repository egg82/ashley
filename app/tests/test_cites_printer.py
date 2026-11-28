"""A read tool only offers candidates: a printers read numbers each printer it returned, and a printer's card goes up
beside her words only when her reply cites its number (`Reply.cites`). A turn that read the printers and cites nothing
puts nothing up, and a number no call returned is dropped."""

import asyncio
from collections.abc import Generator
from dataclasses import replace

import pytest
from ashley import services
from ashley.channels.respond import respond
from ashley.connections.connections import Connections
from ashley.conversations.model import Shown
from ashley.inference.model import ToolCall, ToolCalls
from ashley.inference.reply import Reply
from ashley.printing.printing import Printing
from money_support import HeldConnections
from respond_support import ALANA, Fakes, inbound, wired as wired
from test_shown_tools import FakePrinting


@pytest.fixture
def printers(wired: Fakes) -> Generator[FakePrinting]:
    found = FakePrinting()
    services.register(Printing, found)
    services.register(Connections, HeldConnections())
    yield found
    services.unregister(Connections)


def asked() -> object:
    return replace(inbound("how is the printer", thread=f"person:{ALANA.id}:web", speaker_id=ALANA.id, kind="chat"),
                   audience="owner")


def reads(name: str = "printing_printers") -> ToolCalls:
    return ToolCalls((ToolCall("p0", name, {}),))


def said(*cites: int) -> Reply:
    return Reply(spoken="It is idle.", text="It is idle.", cites=cites)


def hers(wired: Fakes) -> tuple[Shown, ...]:
    [turn] = [t for t in wired.conversations.added if t.author == "ashley"]
    return turn.shown


@pytest.mark.xfail(strict=True, reason="a printers read brings up every printer it returned, cited or not")
def test_a_turn_that_read_the_printers_and_cites_nothing_puts_nothing_up(wired: Fakes, printers: FakePrinting) -> None:
    wired.inference.script = [reads(), said()]
    asyncio.run(respond(asked()))  # type: ignore[arg-type]
    assert hers(wired) == ()
