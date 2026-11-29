"""`GET /api/voice/clips/{token}`: her spoken reply for a satellite or room speaker to play, synthesised as it is
fetched (`Inference.speak`) and streamed as the provider produces it. The token in the URL is the only credential (a
media player cannot send a header); it is random, short-lived (`voice.json`, `clip_retention_s`) and never logged.

Logs `voice.clip` per fetch that started streaming: clip and device ids, `tts_provider` and `tts_model` (the route
that spoke), `tts_first_byte_ms` (request to the first
audio byte), `total_ms` (the wake to that byte, by the database's clock and then this process's), bytes sent, and
whether the stream ended `complete`.

`GET /api/voice/clips/{token}/line`: the line a screen shows beside a clip announced there
(`ashley.channels.kiosk.announce`), under the same token. Never logged."""

import time
from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from .. import services
from ..channels.voice import playback
from ..channels.voice.clips import Clips, ClipsUnavailable
from .models import ErrorResponse
from .voice_timing_models import VoiceLine
from .voice_timings import VoiceStream, played

router = APIRouter()


# The token is read from the path rather than taken as a parameter, so FastAPI declares no 422 for it: any string is a
# token, and one that names no clip is 404. The parameter is declared by hand instead.
_TOKEN = {"name": "token", "in": "path", "required": True, "schema": {"type": "string"},
          "description": "The token in the URL her run sent the device"}


@router.get("/api/voice/clips/{token}", response_class=VoiceStream, response_model=None,
            openapi_extra={"parameters": [_TOKEN]}, responses={
                200: {"model": VoiceLine, "description": "Her voice; the media type is the speech's. With `timings`, "
                                                         "`application/x-ndjson`: one `VoiceLine` per line",
                      "content": {"audio/mpeg": {}, "audio/wav": {}}},
                404: {"model": ErrorResponse},
                422: {"description": "FastAPI's validation error: a `timings` that is not a boolean"},
                503: {"model": ErrorResponse},
            })
async def get_voice_clip(request: Request, timings: bool = False) -> StreamingResponse | JSONResponse:
    """200 the audio, or with `timings` its NDJSON; 404 `not_found` for a token that names no clip or an expired one;
    503 `unavailable` when the clip could not be read or no speech route started; 422 FastAPI's validation error for a
    `timings` that is not a boolean. With `timings`, spans index the clip's `line` (`GET /api/voice/clips/{token}/line`),
    the text a screen holds; a clip with no line, or whose line no longer respells to what was stored, has none."""
    asked = time.perf_counter()
    try:
        found = await playback.speech_for(request.path_params["token"], timings)
    except playback.PlaybackUnavailable:
        return _error(503, "unavailable", "try again shortly")
    if found is None:
        return _error(404, "not_found", "no such clip")
    clip, voiced = found
    return played(voiced, timings, asked, "voice.clip", {"clip": clip.id, "device": clip.device_id},
                  clip.since_wake_ms)


class ClipLine(BaseModel):
    """The line a screen shows while her voice for the clip plays: plain text, as she wrote it."""

    line: str


@router.get("/api/voice/clips/{token}/line", response_model=ClipLine, openapi_extra={"parameters": [_TOKEN]},
            responses={404: {"model": ErrorResponse}, 503: {"model": ErrorResponse}})
async def get_voice_clip_line(request: Request) -> ClipLine | JSONResponse:
    """200 `ClipLine`; 404 `not_found` for a token that names no clip, an expired one, or one no screen shows (a
    satellite's); 503 `unavailable` when the clip could not be read."""
    try:
        clip = await services.get(Clips).get(request.path_params["token"])
    except ClipsUnavailable:
        return _error(503, "unavailable", "try again shortly")
    if clip is None or clip.line is None:
        return _error(404, "not_found", "no such clip")
    return ClipLine(line=clip.line)


def _error(status: int, code: Literal["not_found", "unavailable"], detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content=ErrorResponse(code=code, detail=detail).model_dump())
