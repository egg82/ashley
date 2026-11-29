"""`?timings=1` on the voice routes, over the captured ElevenLabs with-timestamps response read by the real `Timed`: the
answer is NDJSON of a `media` line, then `audio` lines each followed by the `spans` that arrived with it, with every span
mapped back onto the text the page holds; without it the response is the plain audio, byte for byte."""

import base64
import copy
import json
from collections.abc import Generator
from typing import Any

import pytest
from ashley import logs, services
from ashley.channels.lexicon import Lexicon
from ashley.channels.lexicons import Lexicons, NullLexicons
from ashley.channels.voice.clips import Clip, Clips
from ashley.inference.elevenlabs_timed import Timed
from ashley.inference.inference import Inference
from ashley.inference.speech import Speech, SpeechTask
from ashley.api import voice_clips
from fastapi import FastAPI
from fastapi.testclient import TestClient
from test_speech_elevenlabs_timings import LINES, pieces, wire
from contract.conversations_support import events
from test_voice_clips import OneClip
from test_voice_turns_routes import ALANA, CHAT, KIOSK, Voices, app, unwired as unwired
from voice_support import FakeSpeech

PAGE = "The kettle is on, and the lamp light is off."
SAID = "The kettle is on, and the porch light is off."
AUDIO = b"".join(b"\x07" * line["audio_bytes"] for line in LINES)
SENT = [line["alignment"] for line in LINES if line["alignment"] is not None]
CHARACTERS = [c for a in SENT for c in a["characters"]]
STARTS = [t for a in SENT for t in a["character_start_times_seconds"]]
ENDS = [t for a in SENT for t in a["character_end_times_seconds"]]
SEQUENCE = ["media", "audio", "spans", "audio", "audio", "spans", "audio", "audio", "audio"]
VOICES = {(ALANA.household_id, CHAT, 5): PAGE, (ALANA.household_id, KIOSK, 6): PAGE}


class Spoken(FakeSpeech):
    """Answers the captured response through the real `Timed` when asked for timings, and the same audio plain."""

    asked: list[bool]
    lines: list[dict[str, Any]] = LINES

    async def speak(self, task: SpeechTask, text: str, *, conversation_id: int | None = None,
                    timings: bool = False) -> Speech:
        self.spoken.append(text)
        self.asked.append(timings)
        if not timings:
            return await super().speak(task, text, conversation_id=conversation_id)
        timed = Timed(pieces(wire(self.lines), 1000))
        return Speech("audio/mpeg", timed.audio(), "fake", "fake-tts", timed.alignment)


@pytest.fixture
def speech() -> Generator[Spoken]:
    got = Spoken(audio=AUDIO)
    got.asked = []
    yield got


class Said(Voices):
    async def spoken(self, household_id: int, thread: str, turn_id: int, within_s: int) -> str | None:
        return VOICES.get((household_id, thread, turn_id))


class Lamp(NullLexicons):
    async def of(self, household_id: int | None) -> Lexicon:
        return Lexicon({"lamp": "porch"})


@pytest.fixture
def said() -> Generator[Said]:
    yield Said()


def client(speech: FakeSpeech, said: Said) -> TestClient:
    got = app(speech, said)
    services.register(Lexicons, Lamp())
    return got


def lines_of(body: bytes) -> list[dict[str, Any]]:
    assert body.endswith(b"\n")
    return [json.loads(line) for line in body.splitlines()]


@pytest.mark.parametrize("path", ["/api/chat/turns/5/voice", "/api/kiosk/turns/6/voice"])
def test_timings_answer_ndjson_with_spans_mapped_onto_the_text_the_page_holds(
        speech: Spoken, said: Said, path: str) -> None:
    response = client(speech, said).get(path, params={"timings": "1"})
    assert response.status_code == 200 and response.headers["content-type"].startswith("application/x-ndjson")
    assert speech.asked == [True] and speech.spoken == [SAID]
    lines = lines_of(response.content)
    assert [line["type"] for line in lines] == SEQUENCE
    assert lines[0]["media_type"] == "audio/mpeg"
    assert b"".join(base64.b64decode(line["audio_base64"]) for line in lines if line["type"] == "audio") == AUDIO
    spans = [s for line in lines if line["type"] == "spans" for s in line["spans"]]
    assert [(s["from_s"], s["to_s"]) for s in spans] == list(zip(STARTS, ENDS, strict=True))
    assert len(spans) == len(CHARACTERS) == len(SAID)
    assert [(s["start"], s["end"]) for s in spans[:26]] == [(i, i + 1) for i in range(26)]
    assert (spans[26]["start"], spans[30]["end"]) == (26, 30), "the respelled word lands on the word she wrote"
    assert (spans[31]["start"], spans[-1]["end"]) == (30, len(PAGE))


def test_without_timings_the_response_is_the_plain_audio_byte_for_byte(speech: Spoken, said: Said) -> None:
    for query in ({}, {"timings": "0"}):
        response = client(speech, said).get("/api/chat/turns/5/voice", params=query)
        assert response.content == AUDIO and response.headers["content-type"] == "audio/mpeg"
    assert speech.asked == [False, False]


def test_a_provider_with_no_timings_gives_the_media_and_audio_lines_only(speech: Spoken, said: Said) -> None:
    class Plain(Spoken):
        async def speak(self, task: SpeechTask, text: str, *, conversation_id: int | None = None,
                        timings: bool = False) -> Speech:
            return await FakeSpeech.speak(self, task, text, conversation_id=conversation_id)

    plain = Plain(audio=AUDIO)
    lines = lines_of(client(plain, said).get("/api/chat/turns/5/voice", params={"timings": "1"}).content)
    assert [line["type"] for line in lines] == ["media", "audio", "audio"]


def test_an_error_with_timings_is_the_same_json_error(speech: Spoken, said: Said) -> None:
    got = client(speech, said).get("/api/chat/turns/99/voice", params={"timings": "1"})
    assert got.status_code == 404 and got.json()["code"] == "not_found"


def test_the_clip_route_takes_timings_over_the_clips_own_text(speech: Spoken) -> None:
    services.register(Inference, speech)
    services.register(Clips, OneClip(Clip(7, 3, SAID, 0)))
    made = FastAPI()
    made.include_router(voice_clips.router)
    got = TestClient(made).get("/api/voice/clips/tok-en_1", params={"timings": "1"})
    assert got.headers["content-type"].startswith("application/x-ndjson") and speech.spoken == [SAID]
    lines = lines_of(got.content)
    assert [line["type"] for line in lines] == SEQUENCE
    spans = [s for line in lines if line["type"] == "spans" for s in line["spans"]]
    assert [(s["start"], s["end"]) for s in spans] == [(i, i + 1) for i in range(len(SAID))]
    services.unregister(Inference)
    services.unregister(Clips)


def test_a_clip_without_timings_stays_plain(speech: Spoken) -> None:
    services.register(Inference, speech)
    services.register(Clips, OneClip(Clip(7, 3, SAID, 0)))
    made = FastAPI()
    made.include_router(voice_clips.router)
    got = TestClient(made).get("/api/voice/clips/tok-en_1")
    assert got.content == AUDIO and speech.asked == [False]
    services.unregister(Inference)
    services.unregister(Clips)


ALTERED = copy.deepcopy(LINES)
ALTERED[2]["alignment"]["characters"][9] = "q"
MISMATCH = pytest.mark.xfail(strict=True, reason="the routes do not check the provider's characters yet")


@MISMATCH
def test_characters_that_differ_from_the_text_sent_end_the_spans_and_log_the_index(
        speech: Spoken, said: Said, capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()
    capsys.readouterr()
    speech.lines = ALTERED
    got = client(speech, said).get("/api/chat/turns/5/voice", params={"timings": "1"})
    lines = lines_of(got.content)
    assert [line["type"] for line in lines] == ["media", "audio", "spans", "audio", "audio", "audio", "audio", "audio"]
    assert len(lines[2]["spans"]) == 17 and b"".join(
        base64.b64decode(line["audio_base64"]) for line in lines if line["type"] == "audio") == AUDIO
    out = capsys.readouterr().out
    [mismatch] = events(out, "voice.timings.mismatch")
    assert (mismatch["turn"], mismatch["index"]) == ("5", "26")
    assert "kettle" not in out and "porch" not in out


def clipped(speech: Spoken, clip: Clip) -> Any:
    services.register(Inference, speech)
    services.register(Clips, OneClip(clip))
    services.register(Lexicons, Lamp())
    made = FastAPI()
    made.include_router(voice_clips.router)
    got = TestClient(made).get("/api/voice/clips/tok-en_1", params={"timings": "1"})
    services.unregister(Inference)
    services.unregister(Clips)
    services.unregister(Lexicons)
    return got


@MISMATCH
def test_a_clip_a_screen_shows_maps_its_spans_onto_the_line_the_page_holds(speech: Spoken) -> None:
    got = clipped(speech, Clip(7, 3, SAID, 0, PAGE, household_id=ALANA.household_id))
    assert speech.spoken == [SAID] and speech.asked == [True]
    spans = [s for line in lines_of(got.content) if line["type"] == "spans" for s in line["spans"]]
    assert (spans[26]["start"], spans[30]["end"]) == (26, 30) and spans[-1]["end"] == len(PAGE)


@MISMATCH
def test_a_clip_whose_line_no_longer_respells_to_its_body_sends_no_spans(speech: Spoken) -> None:
    got = clipped(speech, Clip(7, 3, SAID, 0, "The kettle is on, and the lantern light is off.",
                               household_id=ALANA.household_id))
    assert [line["type"] for line in lines_of(got.content)] == ["media", "audio", "audio"]
    assert speech.asked == [False]
