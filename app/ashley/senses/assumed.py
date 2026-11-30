"""What she took a vague part of an open-ended errand's ask to mean (`Reminder.assumed`): the person's words as they said
them and her reading of them, which the errand's card shows unconfirmed until its person confirms it
(`Wakes.confirm_assumed`). Fields only: nothing reads either text to decide anything, and neither is ever logged."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

MAX_ASSUMED = 3
MAX_SAID = 80
MAX_TAKEN_AS = 120


@dataclass(frozen=True)
class Assumed:
    """`said`, the person's words for the vague part (1 to `MAX_SAID` characters), and `taken_as`, how she read them
    (1 to `MAX_TAKEN_AS`)."""

    said: str
    taken_as: str


def checked(assumed: Sequence[Assumed]) -> None:
    """Raises ValueError for more than `MAX_ASSUMED`, or a `said` or `taken_as` empty, too long or holding a NUL."""
    if len(assumed) > MAX_ASSUMED:
        raise ValueError(f"at most {MAX_ASSUMED} assumed parts")
    for a in assumed:
        if not (_fits(a.said, MAX_SAID) and _fits(a.taken_as, MAX_TAKEN_AS)):
            raise ValueError(f"an assumed part's said is 1 to {MAX_SAID} characters and taken_as 1 to {MAX_TAKEN_AS}")


def _fits(text: str, most: int) -> bool:
    return 1 <= len(text.strip()) and len(text) <= most and "\x00" not in text


def to_json(assumed: Sequence[Assumed]) -> list[dict[str, str]]:
    return [{"said": a.said, "taken_as": a.taken_as} for a in assumed]


def from_json(raw: object) -> tuple[Assumed, ...]:
    """The parts as stored; none for a row stored before they were kept (`raw` None)."""
    loose: Any = raw
    if not isinstance(raw, list):
        return ()
    return tuple(Assumed(str(p["said"]), str(p["taken_as"])) for p in list[dict[str, object]](loose))
