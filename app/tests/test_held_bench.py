"""Which bench a held call works: what each source of a turn answers for a call (`Tools.bench`), that every wrapper answers
as the source it wraps, and where a held call may run (`senses.held_bench.same`)."""

import asyncio
from collections.abc import Callable
from dataclasses import replace

import pytest
from ashley.channels.model import Inbound, on_bench
from ashley.channels.chat_turns import on_chat
from ashley.channels.on_demand import Loading
from ashley.channels.turn_tools import sources
from ashley.codehost import config as codehost_config
from ashley.evals.reach_guard import ReachGuard
from ashley.inference.model import ToolCall, ToolResult, ToolSpec
from ashley.senses import held_bench
from ashley.senses.held_bench import UNKNOWN, OnBench
from ashley.tools.at_bench import AtBench
from ashley.tools.code_host import TO_BENCH, CodeHostTools
from ashley.tools.composite import CompositeTools
from ashley.tools.only import Only
from ashley.tools.reading import Reading
from ashley.tools.tools import Catalogue, Tools
from ashley.tools.trusting import Trusting

CHAT = on_chat(1, 2, 3, None, "hi")
BENCH = on_bench(1, 2, 5, "hi")


class One(Tools):
    async def catalogue(self) -> Catalogue:
        return Catalogue((ToolSpec("fix", "fix it", {"type": "object"}),), None)

    async def call(self, call: ToolCall) -> ToolResult:
        return ToolResult(call.id, "ok")


def bench_of(tools: Tools, name: str, **arguments: object) -> OnBench | None:
    async def go() -> OnBench | None:
        await tools.catalogue()
        return await tools.bench(ToolCall("c", name, arguments))

    return asyncio.run(go())


def test_every_source_of_a_bench_answers_that_bench_and_the_rest_none() -> None:
    found = sources(BENCH, turn=(1, 2), conversation_id=1)
    at = {k for k, tools in found.items() if isinstance(tools, AtBench)}
    assert {"bench", "tidy", "automations", "skills", "files", "printables", "bench_watch", "look", "image", "media",
            "jobs"} == at
    assert all(asyncio.run(found[k].bench(ToolCall("c", "x", {}))) == OnBench(5) for k in at)
    assert all(asyncio.run(t.bench(ToolCall("c", "x", {}))) is None for k, t in found.items() if k not in at)


@pytest.mark.parametrize(("inbound", "bench"), [
    (replace(CHAT, bench_id=5), OnBench(5, 3)), (replace(CHAT, bench_id=5, moved_to=6), OnBench(6)),
    (replace(CHAT, moved_to=6), OnBench(6))])
def test_a_bench_is_the_chats_unless_the_page_moved_to_it(inbound: Inbound, bench: OnBench) -> None:
    assert asyncio.run(sources(inbound)["bench"].bench(ToolCall("c", "bench_remove", {"piece_id": 1}))) == bench


def test_in_a_chat_with_no_bench_only_an_add_that_names_no_piece_is_the_chats() -> None:
    tools = sources(CHAT)["bench"]
    assert bench_of(tools, "bench_add", kind="note", title="Parts") == OnBench(chat=3)
    assert bench_of(tools, "bench_add", kind="note", title="Parts", links=[{"kind": "part_of", "to": 1}]) == UNKNOWN
    assert bench_of(tools, "bench_remove", piece_id=1) == UNKNOWN


def test_of_the_code_hosts_tools_only_the_one_that_adds_to_the_bench_works_it() -> None:
    tools = CodeHostTools(1, 2, 5, codehost_config.load(), 1000)
    assert asyncio.run(tools.bench(ToolCall("c", TO_BENCH, {}))) == OnBench(5)
    assert asyncio.run(tools.bench(ToolCall("c", "git_tree", {}))) is None


def _wrappers() -> list[Callable[[Tools], Tools]]:
    return [lambda t: Only(t, ("fix",)), Reading, lambda t: Trusting(t, 1, 2), lambda t: Loading(t, frozenset()),
            lambda t: CompositeTools({"a": t}), ReachGuard]


@pytest.mark.parametrize("wrap", _wrappers())
def test_a_wrapper_answers_as_what_it_wraps(wrap: Callable[[Tools], Tools]) -> None:
    assert bench_of(wrap(AtBench(One(), OnBench(5))), "fix") == OnBench(5)
    assert bench_of(wrap(One()), "fix") is None


@pytest.mark.parametrize(("held", "now", "runs"), [
    (None, None, True), (None, OnBench(5), False), (OnBench(5), None, False), (UNKNOWN, None, True),
    (UNKNOWN, OnBench(5, 3), False), (UNKNOWN, UNKNOWN, False), (OnBench(5, 3), OnBench(5, 3), True),
    (OnBench(5), OnBench(5, 3), True), (OnBench(5, 3), OnBench(6, 3), False), (OnBench(5, 3), OnBench(chat=3), False),
    (OnBench(chat=3), OnBench(6, 3), True), (OnBench(chat=3), OnBench(chat=3), True),
    (OnBench(chat=3), OnBench(6, 4), False), (OnBench(chat=3), OnBench(6), False)])
def test_where_a_held_call_may_run(held: OnBench | None, now: OnBench | None, runs: bool) -> None:
    assert held_bench.same(held, now) is runs
    assert held_bench.from_json(held_bench.to_json(held)) == held
