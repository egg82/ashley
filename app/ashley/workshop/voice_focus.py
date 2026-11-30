"""Which bench a person is working at by voice (`docs/decisions.md`, "A bench by voice"): one bench per person, kept in
the database so a voice turn on either site finds it. It holds while voice turns keep coming, and is gone after
`quiet_s` without one (`voice_focus.json`), once its bench is closed, or when ended. `closed_listed` is how many of a
person's closed benches she is shown to choose from, the most recently closed first."""

import json
from abc import abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..services import Service
from .model import Owner

FILE = Path(__file__).with_name("voice_focus.json")


class VoiceFocusUnavailable(Exception):
    """The database could not be reached. Transient."""


@dataclass(frozen=True)
class FocusConfig:
    quiet_s: float
    closed_listed: int

    def __post_init__(self) -> None:
        if self.quiet_s <= 0 or self.closed_listed < 0:
            raise ValueError("quiet_s must be positive and closed_listed not negative")


def parse(raw: object) -> FocusConfig:
    """A FocusConfig from the decoded JSON. Raises ValueError for a key missing or unknown, or a value of the wrong
    type or out of range."""
    loose: Any = raw
    if not isinstance(raw, dict) or set[object](loose) != {"quiet_s", "closed_listed"}:
        raise ValueError("voice_focus.json has exactly quiet_s and closed_listed")
    named = dict[str, object](loose)
    quiet, listed = named["quiet_s"], named["closed_listed"]
    if isinstance(quiet, bool) or not isinstance(quiet, int | float):
        raise ValueError("quiet_s is a number")
    if isinstance(listed, bool) or not isinstance(listed, int):
        raise ValueError("closed_listed is a whole number")
    return FocusConfig(float(quiet), listed)


def load(path: Path = FILE) -> FocusConfig:
    return parse(json.loads(path.read_text(encoding="utf-8")))


class VoiceFocus(Service):
    @classmethod
    def null(cls) -> "VoiceFocus":
        return NullVoiceFocus()

    @abstractmethod
    async def held(self, owner: Owner) -> int | None:
        """The open bench `owner`'s focus is on, renewed now, so the quiet time starts again. None when there is none,
        its bench is closed, or it was last renewed `quiet_s` or more ago (by the database's clock); such a focus is
        deleted. Raises VoiceFocusUnavailable."""

    @abstractmethod
    async def hold(self, owner: Owner, bench_id: int) -> bool:
        """Put `owner`'s focus on their bench `bench_id`, renewed now, in place of any other. False, and nothing
        changes, when `bench_id` is not one of `owner`'s benches. Raises VoiceFocusUnavailable."""

    @abstractmethod
    async def end(self, owner: Owner) -> bool:
        """End `owner`'s focus; whether there was one. Raises VoiceFocusUnavailable."""


class NullVoiceFocus(VoiceFocus):
    """Nothing is wired: no one has a focus, so a voice turn is never a bench's, and putting one raises."""

    async def held(self, owner: Owner) -> int | None:
        return None

    async def hold(self, owner: Owner, bench_id: int) -> bool:
        raise VoiceFocusUnavailable("VoiceFocus is not wired")

    async def end(self, owner: Owner) -> bool:
        raise VoiceFocusUnavailable("VoiceFocus is not wired")
