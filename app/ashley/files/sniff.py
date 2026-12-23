"""What a file is, judged from its bytes: the media type its signature names, else `text/plain` family for UTF-8 text
with no control characters, else nothing. The type the client declared is only checked against it (`Verdict`)."""

import codecs
import re
import struct
from dataclasses import dataclass
from typing import Literal

from .config import FilesConfig, FileType
from .zip_directory import TAIL, Names, locate

Why = Literal["type_not_allowed", "type_mismatch"]
GENERIC = ("", "application/octet-stream", "binary/octet-stream")
_CONTROLS = re.compile(rb"[\x00-\x08\x0b\x0e-\x1f\x7f]")
_STL_HEAD = 84


@dataclass(frozen=True)
class Verdict:
    """`media_type` the file is, or None with `why` it is refused: `type_not_allowed` (no signature of the config and
    not text) or `type_mismatch` (the client named a type the config knows and the file is another)."""

    media_type: str | None
    why: Why | None = None


def sniff(data: bytes, declared: str, config: FilesConfig) -> Verdict:
    """The verdict for `data` that the client said was `declared` (a Content-Type, parameters allowed, or empty)."""
    sniffer = Sniffer(config)
    sniffer.feed(data)
    directory = sniffer.directory()
    if directory is not None:
        sniffer.feed_directory(data[directory[0]:directory[1]])
    return sniffer.verdict(declared)


class Sniffer:
    """The verdict on a file fed in order, a chunk at a time, holding no more of it than its first and last bytes. Once
    all of it is fed, `directory` says which bytes to feed again, to `feed_directory`, before `verdict`."""

    def __init__(self, config: FilesConfig) -> None:
        self._config = config
        self._head_size = max([_STL_HEAD, *(offset + len(want) for kind in config.types for offset, want in kind.magic)])
        self._head = b""
        self._tail = b""
        self._size = 0
        self._decoder = codecs.getincrementaldecoder("utf-8")()
        self._is_text = True
        self._names: dict[str, Names] = {}

    def feed(self, chunk: bytes) -> None:
        self._size += len(chunk)
        if len(self._head) < self._head_size:
            self._head += chunk[:self._head_size - len(self._head)]
        self._tail = chunk[-TAIL:] if len(chunk) >= TAIL else (self._tail + chunk)[-TAIL:]
        self._is_text = self._is_text and _CONTROLS.search(chunk) is None and self._decodes(chunk)

    def directory(self) -> tuple[int, int] | None:
        """The bytes (from, up to) a type this file may be needs read again: a zip's directory. None when none does."""
        wanted = {kind.member for kind in self._config.types if kind.member is not None and self._signed(kind)}
        found = locate(self._tail, self._size) if wanted else None
        if found is not None:
            self._names = {member: Names(member) for member in wanted}
        return found

    def feed_directory(self, chunk: bytes) -> None:
        for names in self._names.values():
            names.feed(chunk)

    def verdict(self, declared: str) -> Verdict:
        """The verdict on what was fed, which the client said was `declared`, as `sniff` gives it."""
        said = declared.split(";")[0].strip().lower()
        found = next((kind.media_type for kind in self._config.types if self._signed(kind) and self._holds(kind)), None)
        if found is None and self._is_text and self._decodes(b"", final=True):
            found = said if said in self._config.text_types else "text/plain"
        if found is None:
            return Verdict(None, "type_not_allowed")
        if said not in GENERIC and self._config.knows(said) and said != found:
            return Verdict(None, "type_mismatch")
        return Verdict(found)

    def _signed(self, kind: FileType) -> bool:
        return all(self._head[offset:offset + len(want)] == want for offset, want in kind.magic)

    def _holds(self, kind: FileType) -> bool:
        """Whether the file also has what `kind` asks beyond its signature: the zip member, the size a binary STL's
        triangle count gives (at least one triangle)."""
        if kind.binary_stl:
            triangles = struct.unpack_from("<I", self._head, 80)[0] if self._size >= _STL_HEAD else 0
            return triangles > 0 and self._size == _STL_HEAD + 50 * triangles
        return kind.member is None or kind.member in self._names and self._names[kind.member].found()

    def _decodes(self, chunk: bytes, final: bool = False) -> bool:
        try:
            self._decoder.decode(chunk, final)
        except UnicodeDecodeError:
            return False
        return True
