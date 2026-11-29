"""ElevenLabs' `/stream/with-timestamps` body: one JSON object per line, each with `audio_base64` and an `alignment`
(characters and their start and end seconds, cumulative across lines) that is null on a line that carries none."""

import base64
import binascii
import json
from collections.abc import AsyncIterator

from .provider import ProviderFailed
from .speech import Alignment


class Timed:
    def __init__(self, body: AsyncIterator[bytes]) -> None:
        self._body = body
        self._characters: list[str] = []
        self._starts: list[float] = []
        self._ends: list[float] = []

    def alignment(self) -> Alignment | None:
        if not self._characters:
            return None
        return Alignment(tuple(self._characters), tuple(self._starts), tuple(self._ends))

    async def audio(self) -> AsyncIterator[bytes]:
        """The decoded audio of each line, collecting the alignment as lines arrive. Lines without audio yield nothing."""
        pending = b""
        async for chunk in self._body:
            pending += chunk
            *lines, pending = pending.split(b"\n")
            for line in lines:
                if (audio := self._take(line)):
                    yield audio
        if (audio := self._take(pending)):
            yield audio

    def _take(self, line: bytes) -> bytes:
        if not line.strip():
            return b""
        try:
            item = json.loads(line)
            aligned = item.get("alignment")
            if aligned is not None:
                characters = [str(c) for c in aligned["characters"]]
                starts = [float(t) for t in aligned["character_start_times_seconds"]]
                ends = [float(t) for t in aligned["character_end_times_seconds"]]
                if not len(characters) == len(starts) == len(ends):
                    raise ValueError("alignment lengths differ")
                self._characters += characters
                self._starts += starts
                self._ends += ends
            return base64.b64decode(item.get("audio_base64") or "", validate=True)
        except (ValueError, KeyError, TypeError, AttributeError, binascii.Error) as e:
            raise ProviderFailed("invalid_output", f"a timed line did not parse: {type(e).__name__}") from e
