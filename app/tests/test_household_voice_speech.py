"""The voice a household chose, on every way she speaks: a page's turn, the kiosk's turn, and a clip (a satellite, a room
speaker, an announcement), each through the real router and `ElevenLabsSpeaker` against an in-process server. A
choice is sent only to its own provider's route, and one that fails is heard in the shipped voice and never rests the
provider."""

from collections.abc import Generator

import httpx2
import pytest
from ashley import logs, services
from ashley.channels.voice.clips import Clip, Clips, NullClips
from ashley.conversations.conversations import Conversations
from ashley.channels.lexicons import Lexicons, NullLexicons
from ashley.evals.house_guard import RecordingInference
from ashley.api.kiosk_device import kiosk_signed_in
from ashley.api.person import person_signed_in
from ashley.inference.elevenlabs_tts import ElevenLabsSpeaker
from ashley.inference.inference import Inference, InferenceUnavailable
from ashley.inference.model import Route
from ashley.inference.router import RoutedInference
from ashley.inference.routes import Routes
from ashley.inference.speech import Voice
from ashley.inference.voices import HouseholdVoices, VoiceChoice, VoicesUnavailable
from ashley.main import create_app
from ashley.settings import Settings
from ashley.signin.model import SignedIn
from contract.conversations_support import events
from fastapi.testclient import TestClient
from respond_support import ALANA, FakeConversations
from speech_support import NONE, MemoryLedger, ScriptedSpeaker, routes_for, run
from test_voice_turns_routes import DEVICE

SHIPPED, CHOSEN = "shipped-id", "chosen-id"
HOME, NEXT_DOOR = ALANA.household_id, ALANA.household_id + 1


class Chosen(HouseholdVoices):
    def __init__(self, stored: dict[int, VoiceChoice], down: bool = False) -> None:
        self.stored, self.down = stored, down

    async def of_household(self, household_id: int) -> VoiceChoice | None:
        if self.down:
            raise VoicesUnavailable("down")
        return self.stored.get(household_id)


class OneTurn(FakeConversations):
    async def spoken(self, household_id: int, thread: str, turn_id: int, within_s: int) -> str | None:
        return "It is noon."


class OneClip(NullClips):
    def __init__(self, household_id: int | None) -> None:
        self.household_id = household_id

    async def get(self, token: str) -> Clip | None:
        return Clip(1, 7, "It is noon.", 100, household_id=self.household_id)


class Server:
    """ElevenLabs answering audio for every voice but those in `refuses`, which get that status."""

    def __init__(self, **refuses: int) -> None:
        self.refuses = {k.replace("_", "-"): v for k, v in refuses.items()}
        self.asked: list[str] = []

    def speaker(self) -> ElevenLabsSpeaker:
        def answer(request: httpx2.Request) -> httpx2.Response:
            voice = request.url.path.split("/")[3]
            self.asked.append(voice)
            status = self.refuses.get(voice, 200)
            return httpx2.Response(status, content=b"audio" if status == 200 else b"{}")
        return ElevenLabsSpeaker("elevenlabs", httpx2.AsyncClient(
            base_url="https://api.test", transport=httpx2.MockTransport(answer)))


def choice(provider: str = "elevenlabs") -> VoiceChoice:
    return VoiceChoice(provider, Voice(CHOSEN, "Willow"))


def routed(server: Server, voices: HouseholdVoices | None, *after: ScriptedSpeaker) -> RoutedInference:
    text = routes_for("speak")
    speak = (Route("elevenlabs", "m", 5.0, params={"voice_id": SHIPPED, "output_format": "mp3_44100_64"}),
             *(Route(s.name, "m", 5.0) for s in after))
    return RoutedInference(Routes(text.by_task, 300.0, {"speak": speak}), (server.speaker(), *after), MemoryLedger(),
                           NONE, voices=voices)


def say(inference: Inference, household_id: int | None = HOME) -> bytes:
    async def scenario() -> bytes:
        speech = await inference.speak("speak", "It is noon.", household_id=household_id)
        return b"".join([c async for c in speech.chunks])
    return run(scenario())


@pytest.fixture(autouse=True)
def unwired() -> Generator[None]:
    yield
    for service in (Conversations, Inference, Lexicons, Clips):
        services.unregister(service)


@pytest.mark.parametrize("timings", ["", "?timings=1"])
@pytest.mark.parametrize("path", ["/api/chat/turns/5/voice", "/api/kiosk/turns/6/voice", "/api/voice/clips/tok"])
def test_every_way_she_speaks_is_in_the_households_voice(path: str, timings: str) -> None:
    server = Server()
    app = create_app(Settings(database_url="", build_version="test", public_url="https://ashley.test"))
    services.register(Conversations, OneTurn())
    services.register(Lexicons, NullLexicons())
    services.register(Clips, OneClip(HOME))
    services.register(Inference, routed(server, Chosen({HOME: choice()})))
    app.dependency_overrides[person_signed_in] = lambda: SignedIn(1, ALANA)
    app.dependency_overrides[kiosk_signed_in] = lambda: DEVICE
    TestClient(app, base_url="https://ashley.test").get(path + timings)
    assert server.asked[0] == CHOSEN


def test_no_choice_another_households_and_no_known_household_are_the_shipped_voice() -> None:
    server = Server()
    inference = routed(server, Chosen({NEXT_DOOR: choice()}))
    say(inference, HOME)
    say(inference, None)
    say(routed(server, None), HOME)
    assert server.asked == [SHIPPED] * 3
    say(inference, NEXT_DOOR)
    assert server.asked[-1] == CHOSEN


@pytest.mark.parametrize("status", [404, 400, 402, 403])
def test_a_voice_the_provider_will_not_speak_is_heard_in_the_shipped_one_and_rests_nothing(
        status: int, capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()
    server = Server(chosen_id=status)
    inference = routed(server, Chosen({HOME: choice()}))
    assert say(inference) == b"audio" and say(inference, None) == b"audio"
    assert server.asked == [CHOSEN, SHIPPED, SHIPPED], "the provider still serves the next household"
    [line] = events(capsys.readouterr().out, "inference.voice_fallback")
    assert (line["household"], line["provider"], line["voice"]) == (str(HOME), "elevenlabs", CHOSEN)
    assert "Willow" not in str(line)


def test_a_provider_that_is_down_rests_after_its_shipped_call_too() -> None:
    server = Server(chosen_id=503, shipped_id=503)
    inference = routed(server, Chosen({HOME: choice()}))
    for _ in range(2):
        with pytest.raises(InferenceUnavailable):
            say(inference)
    assert server.asked == [CHOSEN, SHIPPED]


def test_a_choice_never_reaches_another_providers_route() -> None:
    server = Server()
    say(routed(server, Chosen({HOME: choice("elsewhere")})))
    assert server.asked == [SHIPPED]
    server = Server(chosen_id=404, shipped_id=503)
    assert say(routed(server, Chosen({HOME: choice()}), ScriptedSpeaker("other"))) == b"abcd"


def test_a_choice_that_cannot_be_read_is_the_shipped_voice(capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()
    server = Server()
    assert say(routed(server, Chosen({}, down=True))) == b"audio" and server.asked == [SHIPPED]
    assert len(events(capsys.readouterr().out, "inference.voice_unreadable")) == 1


def test_the_recording_wrapper_passes_the_household_on() -> None:
    server = Server()
    say(RecordingInference(routed(server, Chosen({HOME: choice()}))))
    assert server.asked == [CHOSEN]
