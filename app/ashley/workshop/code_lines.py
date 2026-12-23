"""A location in a code piece's own terms: whole lines of its text, `first` to `last`, counted from 1 and both included.
A line is what a newline ends; a newline at the very end of the text starts no further line. She names the words and
`locate` finds their lines."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Lines:
    first: int
    last: int


def holds(text: str, lines: Lines) -> bool:
    """Whether `lines` is a non-empty run of lines inside `text`."""
    return bool(text) and 1 <= lines.first <= lines.last <= text.removesuffix("\n").count("\n") + 1


def locate(text: str, quote: str) -> Lines | None:
    """The lines of the one place `quote` occurs in `text`, every line it has characters of; None when it occurs
    nowhere or more than once, or holds nothing but newlines."""
    words = quote.strip("\n")
    at = text.find(quote)
    if not words or at < 0 or text.find(quote, at + 1) >= 0:
        return None
    start = at + len(quote) - len(quote.lstrip("\n"))
    first = text.count("\n", 0, start) + 1
    return Lines(first, first + words.count("\n"))
