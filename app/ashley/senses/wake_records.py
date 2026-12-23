"""What the house hands in and what the wakes queue hands back (`ashley.senses.wakes.Wakes`): the records that are not
a reminder. Fields only, never free text."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Literal


@dataclass(frozen=True)
class Wake:
    """One event the house reports: `event_id` HA's id for this run of the automation (`{{ context.id }}`), `event`
    the slug a wake rule answers, `who` the HA `person.*` entity it is about, `what` a slug of what it concerns, `at`
    when it happened."""

    household_id: int
    event_id: str
    event: str
    who: str | None
    what: str | None
    at: datetime


@dataclass(frozen=True)
class Delivery:
    """A fired reminder whose words are to be tried where its route says: for `person_id` of `household_id`, tried
    `attempts` times so far; `device_id` is the satellite or screen this try is at, None for the phone."""

    id: int
    household_id: int
    person_id: int
    attempts: int
    device_id: int | None = None


@dataclass(frozen=True)
class Received:
    """The wake's id, and whether this call stored it (`new`) or it had arrived before."""

    id: int
    new: bool


WatchWhat = Literal["changed", "paused"]


@dataclass(frozen=True)
class WatchWake:
    """A check of a watch that has something to tell (`ashley.watches`): `what` is `changed` or `paused`, and `changes`
    the JSON the check stored, for the kind to render (`decisions.md`, "Watches wake her when what a read returns
    changes, until a condition or a time"). Fields only, never the source's text."""

    household_id: int
    person_id: int
    watch_id: int
    what: WatchWhat
    changes: Mapping[str, object]


@dataclass(frozen=True)
class FilamentOut:
    """A printer out of filament: the `slot` that ran out, in the printer's own numbering, and whether the print is
    `paused`. None is not known."""

    slot: str | None
    paused: bool | None


@dataclass(frozen=True)
class DetectionWake:
    """A camera's detector event she is to speak on (`ashley.channels.kiosk.detected`): the camera's id as `Cameras.roster`
    gives it, the detector's own class (`kind`) and when it saw it (`at`), which with the household identify it. `known` is
    the ids of the camera's recordings when the event was heard, newest first, None when they could not be read: a
    recording not among them is the event's, and with none known she is told no picture is to be had. Fields only,
    never a title. `print_name` and `runout` say what the `Detection`'s do."""

    household_id: int
    camera_id: str
    kind: str
    at: datetime
    known: tuple[str, ...] | None
    print_name: str | None = None
    runout: FilamentOut | None = None


@dataclass(frozen=True)
class SaidBefore:
    """What came before a house wake, for the person it is about: when they last spoke to her (`heard_at`), when she
    last took a turn on a house wake of the same event about them, kept quiet or not (`greeted_at`), and when a turn of
    hers on any house wake about them last went out (`spoke_at`); each None when there was none."""

    heard_at: datetime | None
    greeted_at: datetime | None
    spoke_at: datetime | None
