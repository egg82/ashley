"""Her voice started, with what a page needs to read its timings: the text the speaker was sent, and how it differs from
the text the page holds."""

from dataclasses import dataclass

from ..inference.speech import Speech
from .lexicon import Respelled


@dataclass(frozen=True)
class Voiced:
    """`speech` of `sent`; `respelled` is what the household's words changed between the page's text and `sent`
    (`Lexicon.respell_spans`), for `lexicon.original_offset`."""

    speech: Speech
    sent: str
    respelled: tuple[Respelled, ...]
