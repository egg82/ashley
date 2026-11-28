"""The Roster service (`ashley.services`): an admin adds a person to their own household. Kept apart from `People`, which
channels read, so nothing that reads people can add one: only the people route and the wiring import this module (a
boundary test holds that). Callers import only this module and `model`; the Postgres implementation lives beside it.

Names are people's data, so they are never logged; ids are."""

from abc import abstractmethod

from ..services import Service
from .model import Person
from .people import PeopleUnavailable


class Roster(Service):
    @classmethod
    def null(cls) -> "Roster":
        return NullRoster()

    @abstractmethod
    async def add(self, household_id: int, name: str, by: int) -> Person | None:
        """Add a person called `name`, already checked non-blank, to the household, as the admin `by` asked; the person
        as stored, never an admin, or None when no household has that id. Raises PeopleUnavailable."""


class NullRoster(Roster):
    """What an unwired process sees: every call raises PeopleUnavailable."""

    async def add(self, household_id: int, name: str, by: int) -> Person | None:
        raise PeopleUnavailable("Roster is not wired")
