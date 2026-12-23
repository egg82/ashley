"""The read half of `Removal` (`ashley.services`): what removing a person would touch, and who of a household is removed.
It changes nothing; removing and putting back are `removal`, which only the people route and the wiring import
(`tests/test_settings_boundary.py`).

A footprint is counts and automation ids: never a title, a text or a name of anything private."""

from abc import abstractmethod
from dataclasses import dataclass
from datetime import datetime

from ..services import Service
from .people import PeopleUnavailable


@dataclass(frozen=True)
class Footprint:
    """What is one person's alone, by `decisions.md`, "Removing a person shuts them out at once and ends what is running".
    `automations` are the Home Assistant ids of those they installed, whether or not the house still has them.
    `proton_mailbox` is whether Proton Bridge holds an account of theirs that is not signed out."""

    chats: int
    projects: int
    facts: int
    connections: int
    reminders: int
    watches: int
    automations: tuple[str, ...]
    proton_mailbox: bool
    keep_days: int


@dataclass(frozen=True)
class Gone:
    """A removed person not yet erased. `by` and `by_name` are who removed them, None when the row does not say. They can
    be put back until `until`; `expired` is whether that has passed, by the database's clock, or their erasure has begun."""

    id: int
    name: str
    at: datetime
    by: int | None
    by_name: str | None
    until: datetime
    expired: bool


class RemovalReads(Service):
    @classmethod
    def null(cls) -> "RemovalReads":
        return NullRemovalReads()

    @abstractmethod
    async def footprint(self, household_id: int, person_id: int) -> Footprint | None:
        """What removing the person would touch, read at one moment; None when the household has no such person or they
        are removed. Raises PeopleUnavailable."""

    @abstractmethod
    async def removed(self, household_id: int) -> tuple[Gone, ...]:
        """The household's removed people who are not erased, the latest removed first. Raises PeopleUnavailable."""


class NullRemovalReads(RemovalReads):
    """What an unwired process sees: every call raises PeopleUnavailable."""

    async def footprint(self, household_id: int, person_id: int) -> Footprint | None:
        raise PeopleUnavailable("Removal is not wired")

    async def removed(self, household_id: int) -> tuple[Gone, ...]:
        raise PeopleUnavailable("Removal is not wired")
