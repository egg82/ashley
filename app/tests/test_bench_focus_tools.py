"""Working at a bench by voice, as a turn's tools: every voice turn is offered `focus_bench`, the same whoever the voice
match names; where it named the speaker (`heard_as`) it finds one of that person's benches by the id she reads beside
its title, open or closed (reopening a closed one), holds it as their focus and takes the rest of the turn there; a turn
at their bench has its tools, worked as them, and `leave_bench`. With no voice match no bench is listed or reached."""

import asyncio
from dataclasses import replace

import pytest
from ashley import services
from ashley.channels.model import Inbound
from ashley.channels.turn_tools import for_turn, sources
from ashley.inference.model import ToolCall, ToolResult, ToolSpec
from ashley.live.live import Live
from ashley.tools.arrival import Arrival
from ashley.tools.tools import Catalogue, Tools
from ashley.workshop.model import Owner
from ashley.workshop.voice_focus import VoiceFocus
from ashley.workshop.workshop import Workshop
from bench_focus_support import Benches, FakeFocus
from live_support import FakeLive

VOICE = Inbound(household_id=10, thread="device:7", text="let's open up the light show again", kind="command",
                medium="spoken", audience="present", speaker_id=None, shared=True, place="office", channel="voice",
                later=True, overhears=True)
NAMED = replace(VOICE, heard_as=1)
AT_BENCH = replace(NAMED, moved_to=4)
WEB = Inbound(household_id=10, thread="person:1:web", text="hi", kind="chat", medium="text", audience="owner",
              speaker_id=1, shared=False, place=None, channel="web", later=True, later_by="turn", opens_benches=True,
              on_page=True)


class Everyday(Tools):
    async def catalogue(self) -> Catalogue:
        return Catalogue((ToolSpec("HassTurnOn", "on", {"type": "object"}),), None)

    async def call(self, call: ToolCall) -> ToolResult:
        return ToolResult(call.id, "done")


@pytest.fixture
def shop() -> Benches:
    services.register(Tools, Everyday())
    services.register(Live, FakeLive())
    fake = Benches()
    services.register(Workshop, fake)
    return fake


@pytest.fixture
def focus() -> FakeFocus:
    fake = FakeFocus()
    services.register(VoiceFocus, fake)
    return fake


def catalogue(inbound: Inbound) -> Catalogue:
    return asyncio.run(for_turn(inbound, (5, 6)).catalogue())


def offered(inbound: Inbound) -> list[str]:
    return [s.name for s in catalogue(inbound).specs]


def call(inbound: Inbound, name: str, arrival: Arrival | None = None, **args: object) -> ToolResult:
    return asyncio.run(for_turn(inbound, (5, 6), arrival).call(ToolCall("f", name, args)))


def test_a_voice_that_names_the_speaker_is_offered_working_at_their_bench(shop: Benches, focus: FakeFocus) -> None:
    names = offered(NAMED)
    assert "focus_bench" in names and "leave_bench" not in names and "bench_add" not in names


def test_she_reads_their_benches_open_and_closed_by_id_and_title(shop: Benches, focus: FakeFocus) -> None:
    now = catalogue(NAMED).now or ""
    assert "Light show" in now and "Porch lamp" in now and '"bench_id": 4' in now and '"bench_id": 6' in now


def test_a_voice_turn_at_the_speakers_bench_has_its_tools_worked_as_them_and_a_way_to_leave(
        shop: Benches, focus: FakeFocus) -> None:
    names = offered(AT_BENCH)
    assert {"bench_add", "bench_read", "leave_bench", "focus_bench"} <= set(names)
    assert not call(AT_BENCH, "bench_read").is_error
    assert shop.reads and set(shop.reads) == {(Owner(10, 1), 4)}


def test_a_voice_turn_at_a_bench_cannot_edit_the_households_skills_while_its_talk_can(shop: Benches,
                                                                                    focus: FakeFocus) -> None:
    assert "bench" in sources(AT_BENCH) and "skills" not in sources(AT_BENCH)
    assert "skills" in sources(replace(WEB, thread="bench:4", bench_id=4, opens_benches=False))


@pytest.mark.parametrize("inbound", [WEB, replace(WEB, heard_as=1)])
def test_a_channel_that_names_the_person_has_no_voice_focus(shop: Benches, focus: FakeFocus, inbound: Inbound) -> None:
    names = offered(inbound)
    assert "focus_bench" not in names and "leave_bench" not in names


@pytest.mark.parametrize("inbound", [VOICE, replace(VOICE, moved_to=4)])
def test_with_no_voice_match_a_voice_turn_reaches_no_bench(shop: Benches, focus: FakeFocus, inbound: Inbound) -> None:
    names = offered(inbound)
    assert "focus_bench" in names and not {"leave_bench", "bench_add", "bench_read"} & set(names)
    assert catalogue(inbound).now is None
    arrival = Arrival()
    got = call(inbound, "focus_bench", arrival, bench_id=4)
    assert got.is_error and got.content.startswith("no_speaker:")
    assert focus.put == [] and arrival.bench is None and shop.reopened == []


def test_a_voice_turn_offers_the_same_tools_whoever_the_match_names(shop: Benches, focus: FakeFocus) -> None:
    """The wake warms the prompt before the match is known (`first_step.warm`), so a turn at no bench must not differ."""
    assert offered(VOICE) == offered(NAMED)


@pytest.mark.changes("focus_bench")
def test_focusing_an_open_bench_holds_it_and_takes_the_turn_there(shop: Benches, focus: FakeFocus) -> None:
    arrival = Arrival()
    got = call(NAMED, "focus_bench", arrival, bench_id=4)
    assert not got.is_error and got.changed
    assert focus.put == [(Owner(10, 1), 4)] and arrival.bench == 4 and shop.reopened == []


def test_focusing_a_closed_bench_reopens_it_first(shop: Benches, focus: FakeFocus) -> None:
    arrival = Arrival()
    got = call(NAMED, "focus_bench", arrival, bench_id=6)
    assert not got.is_error and shop.reopened == [6] and focus.put == [(Owner(10, 1), 6)] and arrival.bench == 6


def test_a_chats_own_bench_off_the_lists_is_focused_by_its_id(shop: Benches, focus: FakeFocus) -> None:
    shop.unlisted_ids.append(8)
    arrival = Arrival()
    got = call(NAMED, "focus_bench", arrival, bench_id=8)
    assert not got.is_error and shop.reopened == [] and focus.put == [(Owner(10, 1), 8)] and arrival.bench == 8


@pytest.mark.parametrize("args", [{"bench_id": 9}, {}, {"bench_id": "4"}, {"bench_id": True}])
def test_a_bench_not_theirs_or_a_bad_argument_focuses_nothing(shop: Benches, focus: FakeFocus,
                                                              args: dict[str, object]) -> None:
    arrival = Arrival()
    got = call(NAMED, "focus_bench", arrival, **args)
    assert got.is_error and focus.put == [] and arrival.bench is None and shop.reopened == []


def test_a_focus_out_of_reach_takes_the_turn_nowhere(shop: Benches, focus: FakeFocus) -> None:
    focus.down = True
    arrival = Arrival()
    got = call(NAMED, "focus_bench", arrival, bench_id=4)
    assert got.is_error and got.content.startswith("unavailable:") and arrival.bench is None


@pytest.mark.changes("leave_bench")
def test_leaving_ends_the_focus_and_this_turn_stays_on_the_bench(shop: Benches, focus: FakeFocus) -> None:
    focus.at[Owner(10, 1)] = 4
    arrival = Arrival(4)
    got = call(AT_BENCH, "leave_bench", arrival)
    assert not got.is_error and got.changed
    assert focus.ended == [Owner(10, 1)] and arrival.bench == 4
