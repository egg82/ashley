"""The Removal service (`ashley.services`): an admin removes a person of their own household, and puts them back
(`decisions.md`, "Removing a person shuts them out at once and ends what is running"). Kept apart from `People`, which
channels read, so nothing that reads people can remove one: only the people route and the wiring import this module (a
boundary test holds that). Callers import only this module; the Postgres implementation lives beside it.

Both writes are serialised against each other and every admin write, and refuse a caller who, by the time their turn
comes, is removed or no longer an admin, so two admins removing each other leave one. One log line per change, with ids
and counts only."""

from abc import abstractmethod
from dataclasses import dataclass
from typing import Literal

from .people import PeopleUnavailable
from .removal_reads import NullRemovalReads, RemovalReads

RemoveRefused = Literal["yourself", "not_admin", "not_found"]
"""`yourself`: nobody removes themselves; `not_admin`: the caller is removed or not an admin now; `not_found`: no person
of that household has that id, or they are removed already."""
RestoreOutcome = Literal["restored", "not_admin", "not_found", "expired"]
"""`restored`: the person is of the household now (also when they already were); `not_admin` as above; `not_found`: no
person that household has or had has that id; `expired`: they were removed longer ago than the policy keeps them, or
erasing what was theirs has begun."""


@dataclass(frozen=True)
class Removed:
    """The person is out. `jobs` are the bench jobs of theirs that were cancelled."""

    jobs: tuple[int, ...]


class Removal(RemovalReads):
    @classmethod
    def null(cls) -> "Removal":
        return NullRemoval()

    @abstractmethod
    async def remove(self, household_id: int, person_id: int, by: int) -> Removed | RemoveRefused:
        """Remove a person of `household_id`, as the admin `by` asked, and end what is running for them, all in one
        transaction. Raises PeopleUnavailable, having changed nothing."""

    @abstractmethod
    async def restore(self, household_id: int, person_id: int, by: int) -> RestoreOutcome:
        """Put a removed person of `household_id` back, as the admin `by` asked. What the removal ended stays ended.
        Raises PeopleUnavailable."""


class NullRemoval(NullRemovalReads, Removal):
    """What an unwired process sees: every call raises PeopleUnavailable."""

    async def remove(self, household_id: int, person_id: int, by: int) -> Removed | RemoveRefused:
        raise PeopleUnavailable("Removal is not wired")

    async def restore(self, household_id: int, person_id: int, by: int) -> RestoreOutcome:
        raise PeopleUnavailable("Removal is not wired")
