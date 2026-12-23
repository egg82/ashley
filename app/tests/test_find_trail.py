"""The trail of her `find` calls kept on her turn (`Turn.shown`), and what a page is told of it: each source asked, the
most records one search got from it or that it could not be reached, and nothing of the query or the records."""

import asyncio
from dataclasses import replace

from ashley import services
from ashley.api.receipt_models import SearchedSource, wire_brought_up, wire_searched
from ashley.channels import turn_tools
from ashley.channels.find_tool import FindTools
from ashley.channels.respond import respond
from ashley.conversations.model import Hearer, Shown
from ashley.find.find import Source
from ashley.find.model import Found, Kind, SourceDown
from ashley.inference.model import ToolCall
from ashley.ledger import model as ledger
from ashley.ledger.ledger import Ledger
from respond_support import ALANA, EPOCH, Fakes, wired as wired
from test_find_tool import AskedLedger, alone, finds, hers, said, sources as sources


class Answers(Source):
    """One source giving, search by search, that many records; None for a search that cannot reach it, -1 for one it
    does not serve."""

    def __init__(self, kind: Kind, *each: int | None) -> None:
        self.kind = kind
        self._each = list(each)

    async def find(self, hearer: Hearer, query: str, limit: int) -> tuple[Found, ...] | None:
        n = self._each.pop(0)
        if n is None:
            raise SourceDown(self.kind)
        return None if n < 0 else tuple(Found(self.kind, f"{self.kind}-{i}", "Hardware shop", EPOCH, True) for i in range(n))


def searches(times: int, *asked: Answers) -> tuple[Shown, ...]:
    tools = FindTools(Hearer(10, ALANA.id, True), asked)
    return tuple(s for _ in range(times) for s in asyncio.run(tools.call(finds("boiler").calls[0])).shown)


def read(source: Kind, found: int | None, missed: bool = False) -> SearchedSource:
    return SearchedSource(find_source=source, found_count=found, missed=missed)


def test_the_trail_holds_each_source_asked_with_its_count_and_nothing_of_the_records() -> None:
    shown = searches(1, Answers("memory", 3), Answers("print", 0), Answers("transaction", None), Answers("workshop", -1))
    assert shown == (Shown("searched", "memory/3"), Shown("searched", "print/0"), Shown("searched", "transaction/missed"))
    assert wire_searched(shown) == [read("memory", 3), read("print", 0), read("transaction", None, True)]
    assert wire_brought_up(shown) == []


def test_several_searches_read_as_the_most_one_gave_never_a_sum_and_one_miss_is_said() -> None:
    got = wire_searched(searches(2, Answers("memory", 3, 2), Answers("print", 0, None), Answers("transaction", None, 4)))
    assert got == [read("memory", 3), read("print", None, True), read("transaction", 4, True)]


def test_her_stored_turn_carries_the_trail_of_what_she_searched(wired: Fakes, sources: AskedLedger) -> None:
    wired.inference.script = [finds(), finds(prefix="g"), said()]
    asyncio.run(respond(alone()))
    got = {s.find_source: (s.found_count, s.missed) for s in wire_searched(hers(wired))}
    assert got["memory"] == (1, False) and got["conversation"] == (1, False) and got["transaction"] == (0, False)


def test_a_turn_others_can_read_holds_no_count_of_a_private_source(wired: Fakes, sources: AskedLedger) -> None:
    class Holding(AskedLedger):
        async def transactions(self, household_id: int, query: ledger.TransactionQuery) -> ledger.Page[ledger.Entry]:
            entry = ledger.Entry("t1", "2026-11-01", "Hardware shop", None, 0, None, None, None, None, None, False, False, False, False)
            return ledger.Page((entry,), 1)

    services.register(Ledger, Holding())
    for shared in (replace(alone(), shared=True), replace(alone(), audience="household"), replace(alone(), device_id="hall")):
        wired.conversations.added.clear()
        wired.inference.script = [finds(), said()]
        asyncio.run(respond(shared))
        asked = {s.find_source for s in wire_searched(hers(wired))}
        assert "memory" in asked and not asked & {"transaction", "conversation", "workshop"}


def test_a_source_this_build_does_not_know_is_left_out_of_the_trail() -> None:
    assert wire_searched((Shown("searched", "mail/2"), Shown("searched", "memory/1"))) == [read("memory", 1)]


def test_a_turn_with_no_search_has_no_trail() -> None:
    got = asyncio.run(turn_tools.for_turn(alone()).call(ToolCall("x", "find", {})))
    assert got.is_error and got.shown == ()
