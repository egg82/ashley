"""`ElevenLabsSpeaker` asked for timings, over a real captured `/stream/with-timestamps` response
(`fixtures/elevenlabs_with_timestamps.jsonl`, audio replaced by its byte length), and the plain path unchanged."""

import base64
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx2
import pytest
from ashley.inference.elevenlabs_tts import ElevenLabsSpeaker
from ashley.inference.provider import ProviderFailed
from speech_support import ScriptedSpeaker, router, run

FIXTURE = Path(__file__).parent / "fixtures" / "elevenlabs_with_timestamps.jsonl"
VOICE = "Xb7hH8MSUJpSbSDYk0k2"
PARAMS: dict[str, object] = {"voice_id": VOICE, "output_format": "mp3_44100_64"}
LINES = [json.loads(line) for line in FIXTURE.read_text().splitlines()]


def wire(lines: list[dict[str, Any]]) -> bytes:
    """The response body: each captured line with `audio_base64` rebuilt from placeholder bytes of `audio_bytes`."""
    out = b""
    for line in lines:
        sent = {k: v for k, v in line.items() if k != "audio_bytes"}
        sent["audio_base64"] = base64.b64encode(b"\x07" * line["audio_bytes"]).decode()
        out += json.dumps(sent).encode() + b"\n"
    return out


def pieces(body: bytes, size: int) -> Iterator[bytes]:
    for i in range(0, len(body), size):
        yield body[i:i + size]


def speaker(body: bytes, size: int = 1000) -> tuple[ElevenLabsSpeaker, list[httpx2.Request]]:
    seen: list[httpx2.Request] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, content=pieces(body, size), headers={"content-type": "application/json"})

    client = httpx2.AsyncClient(base_url="https://api.test", headers={"xi-api-key": "k"},
                                transport=httpx2.MockTransport(handle))
    return ElevenLabsSpeaker("elevenlabs", client), seen


async def audio_of(stream: Any) -> bytes:
    data = b"".join([c async for c in stream.chunks])
    await stream.close()
    return data


@pytest.mark.parametrize("size", [1000, 7, 1 << 20])
@pytest.mark.xfail(strict=True, reason="timings not built yet")
def test_the_timed_stream_yields_the_audio_and_the_alignment_in_order(size: int) -> None:
    async def scenario() -> None:
        s, _ = speaker(wire(LINES), size)
        stream = await s.speak("m", PARAMS, "The kettle is on, and so on.", 5.0, timings=True)
        assert len(await audio_of(stream)) == sum(line["audio_bytes"] for line in LINES)
        alignment = stream.alignment()
        assert alignment is not None
        sent = [line["alignment"] for line in LINES if line["alignment"] is not None]
        assert alignment.characters == tuple(c for a in sent for c in a["characters"])
        assert alignment.starts == tuple(t for a in sent for t in a["character_start_times_seconds"])
        assert alignment.ends == tuple(t for a in sent for t in a["character_end_times_seconds"])
        assert len(alignment.characters) == len(alignment.starts) == len(alignment.ends)
        assert list(alignment.starts) == sorted(alignment.starts)

    run(scenario())


@pytest.mark.xfail(strict=True, reason="timings not built yet")
def test_timings_ask_the_with_timestamps_endpoint_with_the_same_body() -> None:
    s, seen = speaker(wire(LINES))
    run(s.speak("m", PARAMS, "Hi.", 5.0, timings=True))
    assert seen[0].url.path == f"/v1/text-to-speech/{VOICE}/stream/with-timestamps"
    assert seen[0].url.params["output_format"] == "mp3_44100_64"
    assert json.loads(seen[0].content) == {"text": "Hi.", "model_id": "m"}


@pytest.mark.xfail(strict=True, reason="timings not built yet")
def test_the_plain_path_keeps_its_endpoint_and_body_and_has_no_alignment() -> None:
    async def scenario() -> None:
        s, seen = speaker(b"abcd")
        stream = await s.speak("m", PARAMS, "Hi.", 5.0)
        assert await audio_of(stream) == b"abcd"
        assert seen[0].url.path == f"/v1/text-to-speech/{VOICE}/stream"
        assert dict(seen[0].url.params) == {"output_format": "mp3_44100_64"}
        assert seen[0].content == b'{"text":"Hi.","model_id":"m"}'
        assert stream.alignment() is None

    run(scenario())


@pytest.mark.xfail(strict=True, reason="timings not built yet")
def test_a_timed_response_that_is_not_json_lines_is_invalid_output() -> None:
    s, _ = speaker(b"not json\n")
    with pytest.raises(ProviderFailed) as e:
        run(s.speak("m", PARAMS, "Hi.", 5.0, timings=True))
    assert e.value.failure == "invalid_output"


@pytest.mark.xfail(strict=True, reason="timings not built yet")
def test_a_provider_without_timings_returns_no_alignment() -> None:
    async def scenario() -> None:
        r, _ = router("speak", ScriptedSpeaker("plain"))
        speech = await r.speak("speak", "hi")
        assert [c async for c in speech.chunks] == [b"ab", b"cd"]
        assert speech.alignment() is None

    run(scenario())
