"""The pronunciation lexicon (`decisions.md`, "Spoken words differ from written ones"): real spellings the voice says
wrong, mapped to spellings it says right. A household's own words are `lexicons.Lexicons`' to read."""

import re
from collections.abc import Mapping, Sequence
from typing import Literal, NamedTuple

WORD = re.compile(r"\w[\w'-]*")
MAX_LENGTH = 64
Refusal = Literal["not_a_word", "blank_spelling", "too_long"]


def refusal(real: str, spoken: str) -> Refusal | None:
    """Why `real` to `spoken` is not an entry: `not_a_word` (a key that is not one word-like token), `blank_spelling`,
    or `too_long`; None when it is one."""
    if WORD.fullmatch(real) is None:
        return "not_a_word"
    if not spoken.strip():
        return "blank_spelling"
    return "too_long" if len(real) > MAX_LENGTH or len(spoken) > MAX_LENGTH else None


class Respelled(NamedTuple):
    """A replaced word: where it sits in the respelled text, and where the real word sat in the original."""

    start: int
    end: int
    original_start: int
    original_end: int


def original_offset(spans: Sequence[Respelled], offset: int) -> int:
    """The offset in the original text of `offset` in the respelled text. A character outside every replaced word lands
    on the same character; inside one, the position is scaled across the real word, so a replaced word's start and end
    land on the real word's start and end."""
    shift = 0
    for span in spans:
        if offset < span.start:
            break
        if offset < span.end:
            width, real = span.end - span.start, span.original_end - span.original_start
            return span.original_start + (offset - span.start) * real // width
        shift = span.original_end - span.end
    return offset + shift


class Lexicon:
    """`respell(text)` replaces each whole word that is a key, matched case-sensitively, with its value; anything else
    is unchanged. Raises ValueError on construction for an entry `refusal` names."""

    def __init__(self, words: Mapping[str, str]) -> None:
        for real, spoken in words.items():
            why = refusal(real, spoken)
            if why is not None:
                raise ValueError(f"lexicon entry {real!r} is refused: {why}")
        self._words = dict(words)
        alternatives = "|".join(re.escape(w) for w in sorted(self._words, key=len, reverse=True))
        self._pattern = re.compile(rf"(?<!\w)(?:{alternatives})(?!\w)") if self._words else None

    def respell(self, text: str) -> str:
        return self.respell_spans(text)[0]

    def respell_spans(self, text: str) -> tuple[str, tuple[Respelled, ...]]:
        """`respell(text)` plus one `Respelled` per replaced word, in order, for `original_offset`."""
        if self._pattern is None:
            return text, ()
        parts: list[str] = []
        spans: list[Respelled] = []
        read = written = 0
        for m in self._pattern.finditer(text):
            parts.append(text[read : m.start()])
            written += m.start() - read
            spoken = self._words[m.group(0)]
            spans.append(Respelled(written, written + len(spoken), m.start(), m.end()))
            parts.append(spoken)
            written += len(spoken)
            read = m.end()
        parts.append(text[read:])
        return "".join(parts), tuple(spans)


EMPTY = Lexicon({})
