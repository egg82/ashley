"""The Unmapped service (`ashley.services`): the OIDC accounts refused because no person has them (`Sessions.refused`
records them), for an admin to let in, map to a person, or dismiss as not the household's. Callers import only this
module and `model`; the Postgres implementation lives beside it.

A refused account is named to the web, the log and the caller only by `identity.sub_prefix` of its sub, its `id`; the
sub itself is never handed out. Its `username` is the provider's name for it and is people's data: shown to the
household, never logged. `python -m ashley.signin unmapped` lists the same rows."""

from abc import abstractmethod
from dataclasses import dataclass
from datetime import datetime

from ..people.model import Person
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


class Unmapped(Service):
    @classmethod
    def null(cls) -> "Unmapped":
        return NullUnmapped()

    @abstractmethod
    async def waiting(self, include_dismissed: bool) -> tuple[Refused, ...]:
        """The refused accounts no person has yet, most recently tried first; the dismissed ones only when asked for.
        Raises SessionsUnavailable."""

    @abstractmethod
    async def dismiss(self, refused_id: str, dismissed: bool, by: int) -> bool:
        """Mark the waiting account `refused_id` as not the household's, or bring it back; False when no waiting account
        has that id. Raises SessionsUnavailable."""

    @abstractmethod
    async def map_to(self, refused_id: str, household_id: int, person_id: int | None, name: str | None,
                     by: int) -> Person | None:
        """Map the waiting account `refused_id` to the person `person_id` of the household, or, with `person_id` None, to a
        new person called `name` (already checked non-blank) added to it, in one step; the person. None, changing
        nothing, when no account is waiting under that id, or the household has no such person. Raises
        SessionsUnavailable."""


class NullUnmapped(Unmapped):
    """What an unwired process sees: every call raises SessionsUnavailable."""

    async def waiting(self, include_dismissed: bool) -> tuple[Refused, ...]:
        raise SessionsUnavailable("Unmapped is not wired")

    async def dismiss(self, refused_id: str, dismissed: bool, by: int) -> bool:
        raise SessionsUnavailable("Unmapped is not wired")

    async def map_to(self, refused_id: str, household_id: int, person_id: int | None, name: str | None,
                     by: int) -> Person | None:
        raise SessionsUnavailable("Unmapped is not wired")
