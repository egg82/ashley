"""A read tool only offers candidates: a printers read numbers each printer it returned, and a printer's card goes up
beside her words only when her reply cites its number (`Reply.cites`). A turn that read the printers and cites nothing
puts nothing up, and a number no call returned is dropped."""

import asyncio
import json
from collections.abc import Generator
from dataclasses import replace

import pytest
from ashley import services
from ashley.channels.landing import Landing
from ashley.channels.model import Inbound
from ashley.channels.respond import LIMITS, respond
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


def asked() -> Inbound:
    return replace(inbound("how is the printer", thread=f"person:{ALANA.id}:web", speaker_id=ALANA.id, kind="chat"),
                   audience="owner")


def reads(name: str = "printing_printers") -> ToolCalls:
    return ToolCalls((ToolCall("p0", name, {}),))


def said(*cites: int) -> Reply:
    return Reply(spoken="It is idle.", text="It is idle.", cites=cites)


def hers(wired: Fakes) -> tuple[Shown, ...]:
    [turn] = [t for t in wired.conversations.added if t.author == "ashley"]
    return turn.shown


def test_a_turn_that_read_the_printers_and_cites_nothing_puts_nothing_up(wired: Fakes, printers: FakePrinting) -> None:
    wired.inference.script = [reads(), said()]
    asyncio.run(respond(asked()))
    assert hers(wired) == ()


def test_the_printer_she_cites_goes_up_as_its_card(wired: Fakes, printers: FakePrinting) -> None:
    wired.inference.script = [reads(), said(2)]
    asyncio.run(respond(asked()))
    assert hers(wired) == (Shown("printer", "02X"),)


def test_a_cite_of_a_number_no_call_returned_is_dropped(wired: Fakes, printers: FakePrinting) -> None:
    wired.inference.script = [reads("printing_ams"), said(9, 1)]
    asyncio.run(respond(asked()))
    assert hers(wired) == (Shown("printer", "01P"),)


def test_each_printer_of_a_read_has_its_own_number(printers: FakePrinting) -> None:
    landing = Landing(asked(), (1, 2), LIMITS)
    first = json.loads(asyncio.run(landing.call(ToolCall("a", "printing_printers", {}))).content)
    second = json.loads(asyncio.run(landing.call(ToolCall("b", "printing_ams", {}))).content)
    assert [p["n"] for p in (*first["printers"], *second["printers"])] == [1, 2, 3, 4]
