"""`turn_tools.AT_BENCH` names every source a turn has only because it works a bench, so a chat filed while her turn runs
holds back all of them until she has read the project (`channels.chat_bench.Filed`)."""

from collections.abc import Generator
from dataclasses import replace

import pytest
from ashley import services
from ashley.channels.chat_turns import on_chat
from ashley.channels.turn_tools import AT_BENCH, sources
from ashley.connections.connections import Connections
from money_support import HeldConnections


@pytest.fixture
def connected() -> Generator[None]:
    services.register(Connections, HeldConnections())
    yield
    services.unregister(Connections)


def test_every_source_only_a_bench_brings_is_at_the_bench(connected: None) -> None:
    turn = on_chat(1, 1, 5, 4, "hi")
    at, off = (set(sources(t, conversation_id=2, turn=(2, 3))) for t in (turn, replace(turn, bench_id=None, chat_id=None)))

    assert at - off | {"bench_run"} == AT_BENCH   # `bench_run` is added beside these, in place of `code`
