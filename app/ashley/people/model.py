"""Who is who, as values. Every id is a Postgres identity."""

from dataclasses import dataclass
from typing import Literal

UnitSystem = Literal["imperial", "metric"]
Clock = Literal["12h", "24h"]


@dataclass(frozen=True)
class QuietHours:
    """A person's own quiet hours (`decisions.md`, "A person's quiet hours hold back what she says on her own"): the
    window from hour `start` up to but not including hour `end` (0 to 23, never equal), in the IANA zone `timezone`.
    It runs across midnight when `start` is the later hour."""

    start: int
    end: int
    timezone: str


@dataclass(frozen=True)
class Person:
    """`admin` is whether they may change what the whole deployment shares now (`decisions.md`, "An admin changes what
    the deployment shares"); False unless the read that built this person selected it. `quiet` is their own quiet
    hours, None when they set none or the read that built this person did not select them (sign-in's does not)."""

    id: int
    household_id: int
    name: str
    admin: bool = False
    quiet: QuietHours | None = None


@dataclass(frozen=True)
class Household:
    """`name` is what the household is called, empty when it has no name. `timezone` is an IANA name (`America/Denver`): the household's local time, for anything said about the time of
    day. `profile` is what she always knows about the household, as prose for the system prompt (who lives there,
    pronouns, pets, how calendars and lists are named); empty when none is set. Standing facts in memory replace
    it. `people` are who is of it now, ordered by id; `past` are those removed from it, ordered by id, read only to name
    whoever an old line is by or about (`ever`). `locale` is a BCP 47 tag (`en-US`) for how dates and numbers are written,
    `unit_system` the units she speaks in, and `clock` whether times are written on a 12- or 24-hour clock; a
    household starts at `en-US`, `imperial` and `24h`. `latitude` and `longitude` are the house's own location in degrees,
    both set or both None; people's data, never logged."""

    id: int
    name: str
    timezone: str
    profile: str
    people: tuple[Person, ...]
    locale: str = "en-US"
    unit_system: UnitSystem = "imperial"
    clock: Clock = "24h"
    latitude: float | None = None
    longitude: float | None = None
    past: tuple[Person, ...] = ()

    @property
    def ever(self) -> tuple[Person, ...]:
        """Everyone an old turn, fact, reminder or setting may name: `people`, then `past`. Never who may act, be
        chosen or be spoken to; that is `people`."""
        return (*self.people, *self.past)


@dataclass(frozen=True)
class HouseholdEdit:
    """What a person may set on their household from the web: every field, whole."""

    name: str
    timezone: str
    profile: str
    locale: str
    unit_system: UnitSystem
    clock: Clock
    latitude: float | None
    longitude: float | None


@dataclass(frozen=True)
class Account:
    """One identity a person has somewhere else, mapped to them explicitly, never guessed: `system` names where
    (`home_assistant`, `discord`, `oidc`) and `external_id` is that system's own id for them
    (`person.alana`, a Discord user id). One person may have several; an external id maps to at most one person.
    `handle` is the account's name on that system when its person linked it themselves (a Discord username), shown
    to that person only and never matched; empty when the admin mapped it."""

    id: int
    household_id: int
    person_id: int
    system: str
    external_id: str
    handle: str = ""
