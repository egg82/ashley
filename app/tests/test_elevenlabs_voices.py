"""`ElevenLabsSpeaker.voices` against an in-process server: every page of the premade voices by name, never one made in the
account, and each failure as `ProviderFailed`."""

import httpx2
import pytest
from ashley.inference.elevenlabs_tts import ElevenLabsSpeaker
from ashley.inference.provider import ProviderFailed
from ashley.inference.speech import Voice
from speech_support import run


def entry(voice: str, name: str, category: str = "premade") -> dict[str, object]:
    return {"voice_id": voice, "name": name, "category": category, "labels": {}}


def speaker(*answers: httpx2.Response) -> tuple[ElevenLabsSpeaker, list[httpx2.Request]]:
    seen: list[httpx2.Request] = []
    left = list(answers)

    def answer(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return left.pop(0)

    return ElevenLabsSpeaker("elevenlabs", httpx2.AsyncClient(
        base_url="https://api.test", transport=httpx2.MockTransport(answer))), seen


def page(*voices: dict[str, object], token: str | None = None) -> httpx2.Response:
    return httpx2.Response(200, json={"voices": list(voices), "has_more": token is not None, "next_page_token": token})


def test_every_page_is_read_and_the_voices_are_by_name() -> None:
    s, seen = speaker(page(entry("w", "Willow"), token="t2"), page(entry("a", "alder"), entry("r", "River")))
    assert run(s.voices(5.0)) == (Voice("a", "alder"), Voice("r", "River"), Voice("w", "Willow"))
    assert [(r.method, r.url.path, r.url.params["category"], r.url.params.get("next_page_token")) for r in seen] == [
        ("GET", "/v2/voices", "premade", None), ("GET", "/v2/voices", "premade", "t2")]


def test_a_voice_made_in_the_account_is_never_named() -> None:
    s, _ = speaker(page(entry("w", "Willow"), entry("c", "Someone's clone", "cloned"), entry("g", "Made", "generated")))
    assert run(s.voices(5.0)) == (Voice("w", "Willow"),)


@pytest.mark.parametrize(("answer", "failure"), [
    (httpx2.Response(401), "unavailable"), (httpx2.Response(422), "error"), (httpx2.Response(503), "unavailable"),
    (httpx2.Response(200, content=b"<html>"), "invalid_output"), (httpx2.Response(200, json=[]), "invalid_output"),
    (httpx2.Response(200, json={"voices": [{"category": "premade", "name": "x"}]}), "invalid_output")])
def test_a_list_that_cannot_be_read_fails_as_a_provider_does(answer: httpx2.Response, failure: str) -> None:
    s, _ = speaker(answer)
    with pytest.raises(ProviderFailed) as e:
        run(s.voices(5.0))
    assert e.value.failure == failure
