"""`open_bench` takes the speaker's page to the bench it opened, as `move_page` does: the turn is the bench's from the
next model step, with its tools and its lead, and her reply is said there."""

import asyncio

import pytest
from ashley.channels.landing import Landing
from ashley.channels.respond import LIMITS, respond
from ashley.channels.tool_loop import Steps
from ashley.inference.model import ToolCall
from ashley.live.events import PageMoved, Shown
from ashley.live.live import Live
from ashley.services import get
from live_support import FakeLive
from ashley.tools import bench_tools
from ashley.tools.arrival import Arrival
from ashley.tools.bench_lead import lead
from ashley.tools.open_bench import OpenBenchTools
from ashley.channels.model import Inbound
from respond_support import ALANA, HOME, Fakes, wired as wired
from test_reply_follows_page import CHAT, REPLY, Shop, add_piece, open_bench, shop as shop, turn_in

OPEN = ToolCall("o", "open_bench", {"title": "Alana comes home"})


def test_opening_a_bench_takes_the_page_there_and_tells_the_arrival(shop: Shop) -> None:
    arrival = Arrival()
    got = asyncio.run(OpenBenchTools(HOME.id, ALANA.id, arrival).call(OPEN))
    assert not got.is_error
    assert arrival.bench == 9 and arrival.fresh
    live = get(Live)
    assert isinstance(live, FakeLive)
    assert live.published == [PageMoved(Shown(HOME.id, ALANA.id), "workshop", 9)]


def test_after_open_bench_alone_the_next_step_has_the_benchs_tools_and_leads(wired: Fakes, shop: Shop) -> None:
    wired.inference.script = [open_bench(), add_piece(), REPLY]
    asyncio.run(respond(CHAT))
    before, after = ([s.name for s in p.tools] for p in (wired.inference.prompts[0], wired.inference.prompts[1]))
    assert "bench_add" not in before and "bench_add" in after
    assert lead(bench_tools.CONFIG.lead_adds) in wired.inference.prompts[1].system["default"].moment
    assert turn_in(wired, "bench:9").turns[-1].text == REPLY.text


def test_the_landing_is_saved_by_open_bench_itself_before_its_result_is_returned(wired: Fakes, shop: Shop) -> None:
    class Saves(Steps):
        def __init__(self) -> None:
            self.saved: list[int | None] = []

        async def arrived(self, inbound: Inbound) -> None:
            self.saved.append(inbound.moved_to)

    saves = Saves()
    landing = Landing(CHAT, (1, 2), LIMITS)
    landing.recording(saves)
    asyncio.run(landing.call(OPEN))
    assert saves.saved == [9] and landing.inbound.moved_to == 9


@pytest.mark.xfail(strict=True, reason="what a tool changed is shown beside her reply")
@pytest.mark.changes("open_bench")
def test_a_bench_opened_says_it_changed_something_and_a_bad_title_does_not(shop: Shop) -> None:
    assert asyncio.run(OpenBenchTools(HOME.id, ALANA.id, Arrival()).call(OPEN)).changed is True
    bad = asyncio.run(OpenBenchTools(HOME.id, ALANA.id, Arrival()).call(ToolCall("o", "open_bench", {"title": ""})))
    assert bad.is_error and bad.changed is False
