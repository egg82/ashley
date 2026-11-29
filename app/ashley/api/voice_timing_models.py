"""Wire models of her voice with character timings (`?timings=1` on `GET /api/chat/turns/{id}/voice`,
`GET /api/kiosk/turns/{id}/voice` and `GET /api/voice/clips/{token}`): one `VoiceLine` per line of the NDJSON body."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, RootModel


class VoiceMedia(BaseModel):
    """The first line: the media type of the audio that follows (`audio/mpeg`, `audio/wav`), for the page to open its
    buffer with."""

    type: Literal["media"]
    media_type: str


class VoiceAudio(BaseModel):
    """The next piece of the audio, base64, to append in the order received."""

    type: Literal["audio"]
    audio_base64: str


class VoiceSpan(BaseModel):
    """One spoken character: `start` to `end` (exclusive) in the text the page holds, counted in Unicode code points,
    voiced from `from_s` to `to_s` seconds after the start of the audio. A character of a respelled word covers its
    share of the word as she wrote it, so `end` may equal `start`."""

    start: int = Field(ge=0)
    end: int = Field(ge=0)
    from_s: float = Field(ge=0)
    to_s: float = Field(ge=0)


class VoiceSpans(BaseModel):
    """Timings that arrived with the audio before this line, in order. A provider with no timings sends none; the text
    never has to be re-sent, since it is the one the page already holds."""

    type: Literal["spans"]
    spans: list[VoiceSpan]


class VoiceLine(RootModel[Annotated[VoiceMedia | VoiceAudio | VoiceSpans, Field(discriminator="type")]]):
    """One line of the `application/x-ndjson` body, told apart by `type`: `media`, then `audio` lines each followed by
    the `spans` that arrived with it."""
