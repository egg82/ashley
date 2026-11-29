"""The read half of `Unmapped` (`ashley.services`): the refused accounts no person has yet, which anything that shows what
waits on an admin may read. Letting one in, mapping or dismissing it is `unmapped`, which only the sign-in route and the
wiring import (`tests/test_settings_boundary.py`).

A refused account is named only by `identity.sub_prefix` of its sub, its `id`. Its `username` is people's data: shown to
the household, never logged."""

from abc import abstractmethod
from dataclasses import dataclass
from datetime import datetime

from ..services import Service
from .sessions import SessionsUnavailable


@dataclass(frozen=True)
class Refused:
    """One refused account: `id` is the 12-hex prefix of its sub's hash, `dismissed` whether an admin said it is not the
    household's (it stays hidden from the waiting list when it tries again)."""

    id: str
    username: str
    last_tried: datetime
    dismissed: bool


class UnmappedReads(Service):
    @classmethod
    def null(cls) -> "UnmappedReads":
        return NullUnmappedReads()

    @abstractmethod
    async def waiting(self, include_dismissed: bool) -> tuple[Refused, ...]:
        """The refused accounts no person has yet, most recently tried first; the dismissed ones only when asked for.
        Raises SessionsUnavailable."""


class NullUnmappedReads(UnmappedReads):
    """What an unwired process sees: the read raises SessionsUnavailable."""

    async def waiting(self, include_dismissed: bool) -> tuple[Refused, ...]:
        raise SessionsUnavailable("Unmapped is not wired")
