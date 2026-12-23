"""A `tool` watch given tools of its own starts over: the read that arms it is made as its checks will be, and the live
watch without tools it replaces is ended, so its baseline never reaches a turn that acts."""

import asyncio
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime

import pytest
from ashley import services
from ashley.watches import arming
from ashley.watches.arming import Ask
from ashley.watches.model import Arm, Armed, Watch
from ashley.watches.tool_reads import Text, ToolReads
from ashley.watches.tool_target import ReadSpec, target_of
from ashley.watches.watches import NullWatches, Watches
from test_watches_tool import FakeReads

NOW = datetime(2026, 11, 13, 20, 0, tzinfo=UTC)
TARGET = target_of(ReadSpec("calendar_events", {}, ("title",), ("events",)))
READING = arming.probe(1, 7, "tool", TARGET, NOW)


@dataclass
class Store(NullWatches):
    held: tuple[Watch, ...]
    did: list[str] = field(default_factory=list[str])

    async def live(self, household_id: int, person_id: int) -> tuple[Watch, ...]:
        return self.held

    async def disarm(self, household_id: int, person_id: int, kind: str, target: str) -> bool:
        self.did.append("disarm")
        return True

    async def arm(self, arm: Arm) -> Armed:
        self.did.append("arm")
        return Armed(9, True)


@pytest.fixture(autouse=True)
def unwired() -> Iterator[None]:
    yield
    for interface in (Watches, ToolReads):
        services.unregister(interface)


@pytest.mark.parametrize(("held", "tools", "did"), [
    (READING, ("todo_change",), ["disarm", "arm"]), (READING, None, ["arm"]),
    (replace(READING, tools=("todo_change",)), ("todo_change",), ["arm"]),
    (replace(READING, target="another"), ("todo_change",), ["arm"])])
def test_only_a_reading_watch_given_tools_is_ended_first(held: Watch, tools: tuple[str, ...] | None,
                                                         did: list[str]) -> None:
    store = Store((held,))
    services.register(Watches, store)
    services.register(ToolReads, FakeReads([Text("{}")]))
    asyncio.run(arming.start(Ask(1, 7, None, "tool", TARGET, None, tools, None, track=("title",)), None, NOW))
    assert store.did == did


@pytest.mark.parametrize("tools", [None, ("todo_change",)])
def test_the_read_that_arms_is_made_as_the_watch_will_check(tools: tuple[str, ...] | None) -> None:
    @dataclass
    class Reads(FakeReads):
        acted: list[bool] = field(default_factory=list[bool])

        async def read(self, household_id: int, person_id: int, tool: str, arguments: object, acts: bool) -> Text:
            self.acted.append(acts)
            return Text('{"events":[]}')

    reads = Reads()
    services.register(ToolReads, reads)
    asyncio.run(arming.look(1, 7, "tool", TARGET, NOW, tools=tools))
    assert reads.acted == [tools is not None]
