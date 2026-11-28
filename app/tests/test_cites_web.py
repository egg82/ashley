"""A web result `look_up` hands back is numbered in the turn's one count, beside the records `find` and the printers
read return, and it goes up beside her words only when her reply cites its number (`Reply.cites`). A result returned and
not cited puts nothing up, and a number no call returned is dropped."""

import asyncio
import json
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime

from ashley import services
from ashley.channels.find_tool import FindTools
from ashley.channels.model import Inbound
from ashley.channels.respond import respond
from ashley.conversations.model import Hearer, Shown
from ashley.find.find import Source
from ashley.find.model import Found
from ashley.inference.model import ToolCall, ToolCalls, ToolResult
from ashley.inference.reply import Reply
from ashley.tools.look_up import LookedUp, LookUpTools, Reference
from ashley.tools.results import Results, bound, current
from ashley.tools.tools import Catalogue, Tools
from pydantic import BaseModel
from respond_support import ALANA, FakeTools, Fakes, inbound, wired as wired
from test_look_up import CONFIG, PLACES, WEB

PAGE = "https://example.org/lecture/tsp"
OTHER = "https://other.example.net/notes"


@dataclass
class Searching(Tools):
    """The look-up's search source: `search_web` numbers `found` into the turn's store, as the real one does."""

    found: tuple[str, ...] = (PAGE, OTHER)
    called: list[ToolCall] = field(default_factory=list[ToolCall])

    async def catalogue(self) -> Catalogue:
        return Catalogue((WEB, PLACES), None)

    async def call(self, call: ToolCall) -> ToolResult:
        for url in self.found:
            current().record(url)
        return ToolResult(call.id, "results")


@dataclass
class LookingUp(FakeTools):
    """The turn's tools: a real `look_up` over `Searching`."""

    found: tuple[str, ...] = (PAGE, OTHER)
    gave: list[ToolResult] = field(default_factory=list[ToolResult])

    def __post_init__(self) -> None:
        self.inner = LookUpTools(lambda: Searching(self.found), CONFIG)

    async def catalogue(self) -> Catalogue:
        return await self.inner.catalogue()

    async def call(self, call: ToolCall) -> ToolResult:
        self.gave.append(await self.inner.call(call))
        return self.gave[-1]


def searched(*results: int) -> list[ToolCalls | BaseModel | Exception]:
    """What the look-up's own model does: one search, then an answer naming `results` as its references."""
    named = [Reference(result=n, what=f"page {n}") for n in results]
    return [ToolCalls((ToolCall("s0", "search_web", {"query": "q"}),)),
            LookedUp(found=True, answer="Here it is.", sources=["example.org"], references=named)]


def asking() -> Inbound:
    return replace(inbound("find me a lecture", thread=f"person:{ALANA.id}:web", speaker_id=ALANA.id, kind="chat"),
                   audience="owner")


def looks_up() -> ToolCalls:
    return ToolCalls((ToolCall("l0", "look_up", {"question": "a lecture on the travelling salesman", "now": "Sat"}),))


def said(*cites: int) -> Reply:
    return Reply(spoken="Here it is.", text="Here it is.", cites=cites)


def hers(wired: Fakes) -> tuple[Shown, ...]:
    [turn] = [t for t in wired.conversations.added if t.author == "ashley"]
    return turn.shown


def run(wired: Fakes, inner: list[ToolCalls | BaseModel | Exception], *cites: int, found: tuple[str, ...] = (PAGE, OTHER)) -> tuple[Shown, ...]:
    tools = LookingUp(found=found)
    services.unregister(Tools)
    services.register(Tools, tools)
    wired.inference.script = [looks_up(), *inner, said(*cites)]
    asyncio.run(respond(asking()))
    assert tools.gave and not tools.gave[0].is_error
    return hers(wired)


def test_a_web_result_she_cites_goes_up_as_its_card(wired: Fakes) -> None:
    assert run(wired, searched(2), 2) == (Shown("web", OTHER),)


def test_a_web_result_returned_and_not_cited_puts_nothing_up(wired: Fakes) -> None:
    assert run(wired, searched(1, 2)) == ()


def test_a_cite_of_a_number_the_turn_never_returned_is_dropped(wired: Fakes) -> None:
    assert run(wired, searched(1), 9) == ()


class Memory(Source):
    kind = "memory"

    async def find(self, hearer: Hearer, query: str, limit: int) -> tuple[Found, ...]:
        return tuple(Found("memory", str(i), f"fact {i}", datetime(2026, 11, 1, tzinfo=UTC), True) for i in (7, 8))


def test_numbers_stay_unique_across_a_find_call_and_a_look_up_call_of_one_turn(wired: Fakes) -> None:
    wired.inference.script = searched(3)
    store = Results()
    with bound(store):
        found = asyncio.run(FindTools(Hearer(1, ALANA.id, True), (Memory(),)).call(ToolCall("f0", "find", {"query": "k"})))
        looked = asyncio.run(LookUpTools(lambda: Searching(), CONFIG).call(ToolCall("l0", "look_up", {"question": "q"})))
    numbers = [r["n"] for r in json.loads(found.content)["records"]] + [r["n"] for r in json.loads(looked.content)["references"]]
    assert numbers == [1, 2, 3]


def test_a_result_that_is_no_web_address_is_cited_without_being_shown(wired: Fakes) -> None:
    assert run(wired, searched(1), 1, found=("ftp://files.example.org/a", OTHER)) == ()
