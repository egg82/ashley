"""The Presence service (`ashley.services`): where the people of a household are now. The first implementation reads Home
Assistant's `person` entities (`home_assistant_presence.HomeAssistantPresence`).

Who is where is people's data: logs carry counts, never ids or places."""

from abc import abstractmethod
from dataclasses import dataclass
from typing import Literal

from ..services import Service


@dataclass(frozen=True)
class Place:
    """Where a person is: `home`, in one of the household's own zones (`zone` is that zone's name as the house gives it),
    or `away`, which is everywhere else. Never coordinates."""

    kind: Literal["home", "zone", "away"]
    zone: str | None = None


class Presence(Service):
    @classmethod
    def null(cls) -> "Presence":
        return NullPresence()

    @abstractmethod
    async def where(self, household_id: int) -> dict[int, Place] | None:
        """Where each mapped person of that household is now. None when it cannot be known (the source unreachable, or
        no one in the household is mapped to it); a person with no mapping is not in it. Logs `presence.read` with the
        count home and duration_ms, or `presence.unknown` with the reason."""

    async def home(self, household_id: int) -> frozenset[int] | None:
        """The ids of the people in that household who are home now, from `where`. None when it cannot be known, never
        an empty set standing in for "unknown": an empty set means everyone mapped is known to be away."""
        placed = await self.where(household_id)
        return None if placed is None else frozenset(i for i, p in placed.items() if p.kind == "home")


class NullPresence(Presence):
    """Knows nothing: what an unwired process sees. Presence is a signal, not a dependency, so it answers None (unknown)
    rather than raising; the reply goes on with the speaker unknown."""

    async def where(self, household_id: int) -> dict[int, Place] | None:
        return None
