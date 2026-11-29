"""Her voice as NDJSON (`voice_timing_models.VoiceLine`): the audio chunks pass through, and after each the character
timings that have arrived with it, mapped back onto the text the page holds. Spans stop for the rest of a stream at the
first provider character that is not the one sent at its index, since from there offsets would land on the wrong words;
`voice.timings.mismatch` logs it with the ids and the index, never the text."""

import base64
import logging
from collections.abc import AsyncIterator, Mapping

from fastapi.responses import StreamingResponse

from .. import logs
from ..channels.lexicon import original_offset
from ..channels.voiced import Voiced
from ..inference.speech import Alignment
from .voice_stream import timed
from .voice_timing_models import VoiceAudio, VoiceLine, VoiceMedia, VoiceSpan, VoiceSpans

log = logging.getLogger("ashley.api.voice")
MEDIA_TYPE = "application/x-ndjson"


class VoiceStream(StreamingResponse):
    """The response class the routes declare, so the contract names `VoiceLine` under the NDJSON media type; what is
    sent is `played`'s."""

    media_type = MEDIA_TYPE


def played(voiced: Voiced, timings: bool, asked: float, event: str, who: Mapping[str, object],
           since_wake_ms: int | None = None) -> StreamingResponse:
    """`voiced` streamed to the caller and logged as `event` (`voice_stream.timed`): its audio as it is, or with
    `timings` the NDJSON of `lines`."""
    speech = voiced.speech
    chunks = timed(speech.chunks, asked, speech.provider, speech.model, event, who, since_wake_ms)
    if not timings:
        return StreamingResponse(chunks, media_type=speech.media_type)
    return StreamingResponse(lines(voiced, chunks, who), media_type=MEDIA_TYPE)


async def lines(voiced: Voiced, chunks: AsyncIterator[bytes], who: Mapping[str, object]) -> AsyncIterator[bytes]:
    """`media`, then each of `chunks` (`voiced.speech.chunks`, possibly wrapped) as an `audio` line followed by the
    `spans` of the characters its `alignment()` has gained, and the rest once the audio ends."""
    yield _line(VoiceMedia(type="media", media_type=voiced.speech.media_type))
    spans = _Spans(voiced, who)
    async for chunk in chunks:
        yield _line(VoiceAudio(type="audio", audio_base64=base64.b64encode(chunk).decode()))
        if (gained := spans.gained(voiced.speech.alignment())):
            yield _line(gained)
    if (gained := spans.gained(voiced.speech.alignment())):
        yield _line(gained)


class _Spans:
    def __init__(self, voiced: Voiced, who: Mapping[str, object]) -> None:
        self._voiced, self._who = voiced, who
        self._done = 0
        self._broken = False

    def gained(self, alignment: Alignment | None) -> VoiceSpans | None:
        """The spans of the characters `alignment` has gained since the last call, up to the first that is not the
        character sent at its index; None when there are none."""
        if alignment is None or self._broken:
            return None
        sent, respelled = self._voiced.sent, self._voiced.respelled
        spans: list[VoiceSpan] = []
        for i in range(self._done, len(alignment.characters)):
            if i >= len(sent) or alignment.characters[i] != sent[i]:
                self._broken = True
                logs.info(log, "voice.timings.mismatch", **self._who, index=i)
                break
            spans.append(VoiceSpan(start=original_offset(respelled, i), end=original_offset(respelled, i + 1),
                                   from_s=alignment.starts[i], to_s=alignment.ends[i]))
        self._done += len(spans)
        return VoiceSpans(type="spans", spans=spans) if spans else None


def _line(line: VoiceMedia | VoiceAudio | VoiceSpans) -> bytes:
    return VoiceLine(line).model_dump_json().encode() + b"\n"
