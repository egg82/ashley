"""`GET /api/chat/turns/{turn_id}/voice`, `GET /api/chats/{chat_id}/turns/{turn_id}/voice` and
`GET /api/kiosk/turns/{turn_id}/voice`: what she chose to say aloud with a turn (`channels.aloud`), synthesised as it is
fetched and streamed as the provider produces it. The caller's own credential decides: a person's session for their web
thread, or for any turn a chat of theirs shows them, on whichever thread it was said; the device cookie for the
kiosk's. A turn on any other thread is a 404, the same as a chat not theirs or deleted, a turn of another chat, one with
no voice or one older than `voice_s` (`channels/spoken.json`); no route confirms that another's chat or turn exists.

With `?timings=1` the body is `application/x-ndjson` (`voice_timing_models.VoiceLine`): the audio and the character
timings as the provider sends them, mapped onto `spoken`. Without it, the audio alone, as ever.

Logs `voice.turn` per fetch that started streaming: the turn id, `by` (`person` or `device`) and that id, `tts_provider`
and `tts_model`, `tts_first_byte_ms`, bytes sent and whether the stream ended `complete`. Never the text."""

import time
from collections.abc import Awaitable
from typing import Any, Literal

from fastapi import APIRouter
from fastapi.responses import JSONResponse, StreamingResponse

from ..channels import aloud
from ..channels.voiced import Voiced
from . import chat, kiosk
from .chats import ChatId
from .kiosk_device import Kiosk
from .models import ErrorResponse
from .person import Person
from .voice_timing_models import VoiceLine
from .voice_timings import VoiceStream, played

router = APIRouter()
_VOICE: dict[int | str, dict[str, Any]] = {
    200: {"model": VoiceLine, "description": "Her voice; the media type is the speech's. With `timings`, "
                                             "`application/x-ndjson`: one `VoiceLine` per line",
          "content": {"audio/mpeg": {}, "audio/wav": {}}},
    401: {"model": ErrorResponse, "description": "`unauthorized`"},
    404: {"model": ErrorResponse, "description": "`not_found`: not a turn of this thread or chat with a voice, or past "
                                                 "`voice_s`"},
    422: {"model": ErrorResponse, "description": "a non-integer turn id or a `timings` that is not a boolean gets "
                                                 "FastAPI's own validation error, which is not this schema"},
    503: {"model": ErrorResponse, "description": "`unavailable`"}}


@router.get("/api/chat/turns/{turn_id}/voice", response_class=VoiceStream, response_model=None, responses=_VOICE)
async def chat_turn_voice(turn_id: int, signed_in: Person, timings: bool = False) -> StreamingResponse | JSONResponse:
    """200 the audio, or with `timings` its NDJSON; 401 `unauthorized`; 404 `not_found`; 422 FastAPI's validation error
    for a non-integer id or a `timings` that is not a boolean; 503 `unavailable`."""
    who = signed_in.person
    return await _voice(aloud.voiced_of(who.household_id, chat.thread_of(signed_in), turn_id, timings), turn_id,
                        "person", who.id, timings)


@router.get("/api/chats/{chat_id}/turns/{turn_id}/voice", response_class=VoiceStream, response_model=None,
            responses=_VOICE)
async def chats_turn_voice(chat_id: ChatId, turn_id: int, signed_in: Person,
                           timings: bool = False) -> StreamingResponse | JSONResponse:
    """200 the audio, or with `timings` its NDJSON; 401 `unauthorized`; 404 `not_found`; 422 FastAPI's validation error
    for an id out of its model or a `timings` that is not a boolean; 503 `unavailable`."""
    who = signed_in.person
    return await _voice(aloud.voiced_in_chat(who.household_id, who.id, chat_id, turn_id, timings), turn_id, "person",
                        who.id, timings)


@router.get("/api/kiosk/turns/{turn_id}/voice", response_class=VoiceStream, response_model=None, responses=_VOICE)
async def kiosk_turn_voice(turn_id: int, device: Kiosk, timings: bool = False) -> StreamingResponse | JSONResponse:
    """200 the audio, or with `timings` its NDJSON; 401 `unauthorized`; 404 `not_found`; 422 FastAPI's validation error
    for a non-integer id or a `timings` that is not a boolean; 503 `unavailable`."""
    return await _voice(aloud.voiced_of(device.household_id, kiosk.thread_of(device), turn_id, timings), turn_id,
                        "device", device.id, timings)


async def _voice(voiced: Awaitable[Voiced | None], turn_id: int, by: Literal["person", "device"], caller: int,
                 timings: bool) -> StreamingResponse | JSONResponse:
    asked = time.perf_counter()
    try:
        got = await voiced
    except aloud.AloudUnavailable:
        return _unavailable()
    if got is None:
        return _no_voice()
    return played(got, timings, asked, "voice.turn", {"turn": turn_id, "by": by, by: caller})


def _no_voice() -> JSONResponse:
    return _error(404, "not_found", "no such voice")


def _unavailable() -> JSONResponse:
    return _error(503, "unavailable", "try again shortly")


def _error(status: int, code: Literal["not_found", "unavailable"], detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content=ErrorResponse(code=code, detail=detail).model_dump())
