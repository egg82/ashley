"""A bench by voice, end to end: a wake whose voice names the speaker is at the bench their focus holds (`moved_to`), and
none without a voice match; such a turn is that bench's, with its tools, both sides of the exchange in its talk, shown on
the owner's open bench, and her reply still heard in the room; and focusing a bench by voice takes the rest of the turn
there."""

import asyncio
import dataclasses
import logging
from collections.abc import Generator
from dataclasses import dataclass, field, replace

import pytest
from ashley import services
from ashley.channels.model import Device, Satellite
from ashley.channels.respond import respond
from ashley.channels.voice.run import Run
from ashley.channels.voice.voices import Enrolled, OwnPrint, PersonPrints, Voices
from ashley.conversations.model import Conversation
from ashley.inference.inference import Inference
from ashley.inference.model import ToolCall, ToolCalls
from ashley.inference.reply import Reply
from ashley.inference.speech import AudioFormat
from ashley.inference.voiceprint import Voiceprint
from ashley.live.events import Shown, ThreadTurn
from ashley.live.live import Live
from ashley.senses.presence import Presence
from ashley.workshop.model import Owner
from ashley.workshop.voice_focus import VoiceFocus
from ashley.workshop.workshop import Workshop
from bench_focus_support import Benches, FakeFocus
from live_support import FakeLive
from respond_support import ALANA, HOME, FakePresence, Fakes, inbound, wired as wired
from voice_support import FRAME, LOGS_ONLY, FakeLink, FakeSpeech, FakeTurnLoop, pipeline

REPLY = Reply(spoken="The strip is on pin four.", text="The strip is on pin four.")
VOICE = replace(inbound("which pin is the strip on", thread="device:7", medium="spoken"), channel="voice", later=True,
                heard_as=ALANA.id, overhears=True)
AT_BENCH = replace(VOICE, moved_to=9)


@pytest.fixture
def shop(wired: Fakes) -> Benches:
    fake = Benches(open_ids=[9])
    services.register(Workshop, fake)
    wired.tools.specs = ()
    return fake


@pytest.fixture
def live(wired: Fakes) -> FakeLive:
    fake = FakeLive()
    services.register(Live, fake)
    return fake


@pytest.fixture
def focus() -> Generator[FakeFocus]:
    fake = FakeFocus()
    services.register(VoiceFocus, fake)
    yield fake
    services.unregister(VoiceFocus)


def on(wired: Fakes, thread: str) -> Conversation:
    found = asyncio.run(wired.conversations.on_thread(HOME.id, thread))
    assert found is not None
    return found


def tools_in(wired: Fakes, step: int) -> set[str]:
    return {s.name for s in wired.inference.prompts[step].tools}


def test_a_voice_turn_at_the_speakers_bench_is_said_in_its_talk_and_heard_in_the_room(
        wired: Fakes, shop: Benches, live: FakeLive) -> None:
    wired.inference.script = [REPLY]
    out = asyncio.run(respond(AT_BENCH))
    assert out.body == REPLY.spoken and out.medium == "spoken"
    talk, room = on(wired, "bench:9"), on(wired, "device:7")
    assert [(t.author, t.text) for t in talk.turns] == [("person", VOICE.text), ("ashley", REPLY.text)]
    assert talk.turns[0].carried_from == room.turns[0].id and room.turns[1].continued_on == 9


def test_a_voice_turn_at_the_speakers_bench_has_its_tools(wired: Fakes, shop: Benches, live: FakeLive,
                                                         focus: FakeFocus) -> None:
    wired.inference.script = [REPLY]
    asyncio.run(respond(AT_BENCH))
    assert {"bench_add", "leave_bench"} <= tools_in(wired, 0)


def continued(caplog: pytest.LogCaptureFixture) -> dict[str, object]:
    [fields] = [getattr(r, "fields") for r in caplog.records if r.getMessage() == "respond.continued"]
    return fields


def test_a_voice_turn_at_a_bench_logs_no_bench_beside_the_devices_conversation(
        wired: Fakes, shop: Benches, live: FakeLive, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, "ashley.channels")
    wired.inference.script = [REPLY]
    asyncio.run(respond(AT_BENCH))
    fields = continued(caplog)
    assert fields["voiced"] is True and "conversation" in fields and not {"bench", "talk"} & set(fields)


def test_a_page_moved_to_a_bench_still_logs_the_bench_and_its_talk(wired: Fakes, shop: Benches, live: FakeLive,
                                                                   caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, "ashley.channels")
    chat = replace(inbound("work on the light show", thread="person:1:web", speaker_id=ALANA.id, kind="chat"),
                   audience="owner", shared=False, place=None, channel="web", later=True, later_by="turn", on_page=True)
    wired.inference.script = [ToolCalls((ToolCall("m", "move_page", {"to": "bench", "bench_id": 9}),)), REPLY]
    asyncio.run(respond(chat))
    fields = continued(caplog)
    assert fields["bench"] == 9 and "talk" in fields and "voiced" not in fields


def test_her_bench_turn_by_voice_is_shown_on_the_owners_open_bench(wired: Fakes, shop: Benches,
                                                                    live: FakeLive) -> None:
    wired.inference.script = [REPLY]
    asyncio.run(respond(AT_BENCH))
    assert ThreadTurn(Shown(HOME.id, ALANA.id), "bench:9") in live.published


def test_focusing_a_bench_by_voice_takes_the_rest_of_the_turn_there(wired: Fakes, shop: Benches, live: FakeLive,
                                                                     focus: FakeFocus) -> None:
    wired.inference.script = [ToolCalls((ToolCall("f", "focus_bench", {"bench_id": 9}),)), REPLY]
    out = asyncio.run(respond(VOICE))
    assert focus.put == [(Owner(HOME.id, ALANA.id), 9)]
    assert "bench_add" not in tools_in(wired, 0) and "bench_add" in tools_in(wired, 1)
    assert on(wired, "bench:9").turns[-1].text == REPLY.text and out.body == REPLY.spoken


def test_without_a_voice_match_she_is_offered_no_bench_even_when_presence_names_the_speaker(
        wired: Fakes, shop: Benches, live: FakeLive, focus: FakeFocus) -> None:
    services.register(Presence, FakePresence(frozenset({ALANA.id})))
    wired.inference.script = [ToolCalls((ToolCall("f", "focus_bench", {"bench_id": 9}),)), REPLY]
    asyncio.run(respond(replace(VOICE, heard_as=None)))
    assert "bench_add" not in tools_in(wired, 0) and "bench_add" not in tools_in(wired, 1)
    assert focus.put == [] and asyncio.run(wired.conversations.on_thread(HOME.id, "bench:9")) is None


DEVICE = Device(7, HOME.id, "office echo", "office", "present", "spoken", "command")
DECIDES = dataclasses.replace(LOGS_ONLY, decides=True)


@dataclass
class Printing(FakeSpeech):
    """Makes the voiceprint (1, 0) of every utterance."""

    async def voiceprint(self, format: AudioFormat, pcm: bytes, *, conversation_id: int | None = None) -> Voiceprint:
        return Voiceprint((1.0, 0.0), "titanet", format.duration_ms(len(pcm)))


@dataclass
class OnePrint(Voices):
    """Alana's print is (1, 0); nobody is being enrolled."""

    people: tuple[PersonPrints, ...] = field(default_factory=lambda: (PersonPrints(ALANA.id, ((1.0, 0.0),)),))

    async def prints(self, household_id: int, model: str) -> tuple[PersonPrints, ...]:
        return self.people

    async def own(self, person_id: int) -> tuple[OwnPrint, ...]:
        raise AssertionError("not used")

    async def arm(self, device_id: int, person_id: int, wakes: int, until: object) -> None:
        raise AssertionError("not used")

    async def enrol(self, device_id: int, voiceprint: Voiceprint) -> Enrolled | None:
        return None

    async def forget(self, person_id: int) -> int:
        raise AssertionError("not used")


def wake(focus: FakeFocus, decides: bool) -> FakeTurnLoop:
    """One run to the turn loop, Alana home and her print matching; the clip store is unwired, so it ends there."""
    services.register(Inference, Printing())
    services.register(Voices, OnePrint())
    services.register(Presence, FakePresence(frozenset({ALANA.id})))
    loop = FakeTurnLoop()

    async def scenario() -> None:
        run = Run(Satellite(DEVICE, "10.0.0.9", None), FakeLink(), pipeline(loop, policy=DECIDES if decides else LOGS_ONLY))
        for _ in range(20):
            run.audio(FRAME)
        run.end_audio()
        await asyncio.wait_for(run.go(), 5)

    try:
        asyncio.run(scenario())
    finally:
        for interface in (Inference, Voices, Presence):
            services.unregister(interface)
    return loop


def test_a_wake_whose_voice_names_the_speaker_is_at_the_bench_their_focus_holds(focus: FakeFocus) -> None:
    focus.at[Owner(HOME.id, ALANA.id)] = 9
    asked = wake(focus, decides=True).asked[0]
    assert (asked.heard_as, asked.moved_to) == (ALANA.id, 9) and focus.asked == [Owner(HOME.id, ALANA.id)]


@pytest.mark.parametrize("decides", [False, True])
def test_a_wake_naming_no_one_or_with_no_focus_is_at_no_bench(focus: FakeFocus, decides: bool) -> None:
    asked = wake(focus, decides).asked[0]
    assert asked.moved_to is None
    if not decides:
        assert asked.heard_as is None and focus.asked == []


def test_a_focus_out_of_reach_leaves_the_wake_answered_at_no_bench(focus: FakeFocus) -> None:
    focus.down = True
    loop = wake(focus, decides=True)
    assert len(loop.asked) == 1 and loop.asked[0].moved_to is None
