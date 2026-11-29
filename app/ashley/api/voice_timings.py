"""Her voice as NDJSON (`voice_timing_models.VoiceLine`): the audio chunks pass through, and after each the character
timings that have arrived with it, mapped back onto the text the page holds."""

import base64
from collections.abc import AsyncIterator, Mapping, Sequence

from fastapi.responses import StreamingResponse

from ..channels.lexicon import Respelled, original_offset
from ..inference.speech import Alignment, Speech
from .voice_stream import timed
from .voice_timing_models import VoiceAudio, VoiceLine, VoiceMedia, VoiceSpan, VoiceSpans

MEDIA_TYPE = "application/x-ndjson"


class VoiceStream(StreamingResponse):
    """The response class the routes declare, so the contract names `VoiceLine` under the NDJSON media type; what is
    sent is `played`'s."""

    media_type = MEDIA_TYPE


def played(speech: Speech, respelled: Sequence[Respelled], timings: bool, asked: float, event: str,
           who: Mapping[str, object], since_wake_ms: int | None = None) -> StreamingResponse:
    """`speech` streamed to the caller and logged as `event` (`voice_stream.timed`): its audio as it is, or with
    `timings` the NDJSON of `lines`."""
    chunks = timed(speech.chunks, asked, speech.provider, speech.model, event, who, since_wake_ms)
    if not timings:
        return StreamingResponse(chunks, media_type=speech.media_type)
    return StreamingResponse(lines(speech, chunks, respelled), media_type=MEDIA_TYPE)


async def lines(speech: Speech, chunks: AsyncIterator[bytes], respelled: Sequence[Respelled]) -> AsyncIterator[bytes]:
    """`media`, then each of `chunks` (`speech.chunks`, possibly wrapped) as an `audio` line followed by the `spans`
    of the characters `speech.alignment()` has gained, and the rest once the audio ends. `respelled` is what the text
    sent to the speaker changed (`Lexicon.respell_spans`), empty when it sent the page's text."""
    yield _line(VoiceMedia(type="media", media_type=speech.media_type))
    sent = 0
    async for chunk in chunks:
        yield _line(VoiceAudio(type="audio", audio_base64=base64.b64encode(chunk).decode()))
        sent, spans = _gained(speech.alignment(), sent, respelled)
        if spans:
            yield _line(VoiceSpans(type="spans", spans=spans))
    sent, spans = _gained(speech.alignment(), sent, respelled)
    if spans:
        yield _line(VoiceSpans(type="spans", spans=spans))


def _gained(alignment: Alignment | None, sent: int, respelled: Sequence[Respelled]) -> tuple[int, list[VoiceSpan]]:
    if alignment is None:
        return sent, []
    gained = [VoiceSpan(start=original_offset(respelled, i), end=original_offset(respelled, i + 1),
                        from_s=alignment.starts[i], to_s=alignment.ends[i])
              for i in range(sent, len(alignment.characters))]
    return len(alignment.characters), gained


def _line(line: VoiceMedia | VoiceAudio | VoiceSpans) -> bytes:
    return VoiceLine(line).model_dump_json().encode() + b"\n"
