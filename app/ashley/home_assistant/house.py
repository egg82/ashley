"""The House port: everything she can see and change in a household's house, as neutral records. `ha_house.HaHouse`
implements it over Home Assistant's REST and WebSocket APIs; her tools (`ashley.tools.house_*`) and the proposal gate
ask only this module, so swapping Home Assistant changes the adapter alone.

Records carry ids, names and a flat `fields` mapping with the keys named per kind below; the adapter maps its own
vocabulary onto them. A record's contents are the household's data and are never logged.

Every change names an *operation key* (`perform:<action>`, `write:config:<kind>`, `delete:config:<kind>`,
`create:record:<kind>`, `update:record:<kind>`, `delete:record:<kind>`, `remove:integration`); which keys are
irreversible is data (`irreversible.json`, `irreversible.is_irreversible`), and the adapter does not decide it."""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Collection, Mapping
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from ..cameras.model import Candidate, LiveConfig, LiveSignal

RecordKind = Literal["device", "entity", "area", "floor", "label", "integration"]
"""device: name, area, manufacturer, model, version, integration, disabled. entity: name, domain, device, area,
integration, aliases, disabled, hidden, exposed. area: name, floor, aliases. floor: name, level, aliases. label: name.
integration: title, domain, state, disabled."""

ConfigKind = Literal["automation", "script", "helper"]
"""An automation or script is its config object; a helper is `{"type": <input_boolean|input_number|...>, ...fields}`
and its id is `<type>:<id>`."""

RECORD_KINDS: tuple[RecordKind, ...] = ("device", "entity", "area", "floor", "label", "integration")
CONFIG_KINDS: tuple[ConfigKind, ...] = ("automation", "script", "helper")


def config_kind(kind: str) -> ConfigKind | None:
    """`kind` as a ConfigKind; None when it is not one."""
    return next((k for k in CONFIG_KINDS if k == kind), None)


def record_kind(kind: str) -> RecordKind | None:
    """`kind` as a RecordKind; None when it is not one."""
    return next((k for k in RECORD_KINDS if k == kind), None)


class HouseUnavailable(Exception):
    """The house could not be reached, or answered in a way this does not read. What was asked may or may not have
    happened; the message names the step, never a body, a config or the token."""


class HouseRejected(Exception):
    """The house refused what it was given. `message` is its own reason, which names fields and nothing else."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class State:
    """One thing in the house now: its `id`, `name`, `state`, its `area` (None for none), `domain`, `attributes` and
    when its state last `changed` (None when the house does not say). `aliases` are the other names it answers to and
    `area_aliases` its area's. `featured` is whether the household lists it for her by name up front."""

    id: str
    name: str
    state: str
    domain: str
    area: str | None
    attributes: Mapping[str, Any]
    changed: datetime | None = None
    aliases: tuple[str, ...] = ()
    area_aliases: tuple[str, ...] = ()
    featured: bool = False


@dataclass(frozen=True)
class Snapshot:
    """A camera's picture as the house gave it: its bytes and the media type the house said. Never logged."""

    data: bytes
    media_type: str


@dataclass(frozen=True)
class Axis:
    """One way a device moves: `step`, the number entity holding how many degrees a press goes, and the button entities
    that press it toward the device's own right or up (`plus`) and left or down (`minus`)."""

    step: str
    plus: str
    minus: str


@dataclass(frozen=True)
class PanTilt:
    """A device whose entities pan, tilt or both: its registry id, its `name`, and each `Axis` it has (None for the one
    it lacks)."""

    device: str
    name: str
    pan: Axis | None
    tilt: Axis | None


@dataclass(frozen=True)
class Event:
    """One thing a camera's own detector captured, as the house lists it: its `id` and its `title`, the label exactly as
    the house writes it. Never logged."""

    id: str
    title: str


@dataclass(frozen=True)
class Preview:
    """An event's `title` and its preview `picture`, as the house gave it (it may be animated). Never logged."""

    title: str
    picture: Snapshot


@dataclass(frozen=True)
class Record:
    kind: RecordKind
    id: str
    name: str
    fields: Mapping[str, Any]


@dataclass(frozen=True)
class Reading:
    """One entry of a history: `state` at `at`, with the thing's `attributes` then (empty when the house gives none)."""

    at: datetime
    state: str
    attributes: Mapping[str, Any] = field(default_factory=dict[str, Any])


@dataclass(frozen=True)
class Series:
    id: str
    readings: tuple[Reading, ...]


@dataclass(frozen=True)
class LogEntry:
    at: datetime
    id: str | None
    name: str
    message: str


@dataclass(frozen=True)
class ActionInfo:
    """An action the house offers (`light.turn_on`): what it does, its fields (name to description), and whether it
    returns data: `none`, `optional` or `only` (an action that only returns data changes nothing)."""

    name: str
    description: str
    fields: Mapping[str, str]
    response: Literal["none", "optional", "only"]


@dataclass(frozen=True)
class Performed:
    """What an action did: the things whose state it changed, and the data it returned, if any."""

    changed: tuple[State, ...] = ()
    response: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class ConfigItem:
    """One automation, script or helper: its config `id` (None for an automation the house runs but holds no config
    for, written in YAML, which cannot be read or written by id) and `name`. An automation or script also names the
    `thing` it shows as in `states` and when it last ran (`last_ran`, None for never); an automation whether it is
    `enabled`."""

    id: str | None
    name: str
    thing: str | None = None
    enabled: bool | None = None
    last_ran: datetime | None = None


@dataclass(frozen=True)
class Window:
    start: datetime
    end: datetime
    ids: tuple[str, ...] = ()


class House(ABC):
    @abstractmethod
    def offered(self) -> bool:
        """Whether there is a house at all; her house tools are offered only then."""

    @abstractmethod
    async def states(self) -> tuple[State, ...]:
        """Everything in the house with its state, areas resolved (an entity's own, else its device's) and the
        names it answers to. Raises HouseUnavailable."""

    @abstractmethod
    async def records(self, kind: RecordKind) -> tuple[Record, ...]:
        """Every record of the kind. Raises HouseUnavailable."""

    @abstractmethod
    async def snapshot(self, camera: str) -> Snapshot | None:
        """The still the camera `camera` (an entity id) gives now; None when it gives none on demand (a camera that
        only streams, or is off). Asks the house for the camera's stream types, then the proxy once. Raises HouseUnavailable."""

    async def live_config(self, camera: str) -> LiveConfig:
        """What a browser needs to open a live feed of the camera `camera`. Raises HouseRejected when it has no WebRTC
        feed, HouseUnavailable."""
        raise HouseUnavailable("no live feed")

    def live_feed(self, camera: str, offer: str) -> AbstractAsyncContextManager[AsyncIterator[LiveSignal]]:
        """Pass the browser's `offer` (SDP) to the camera and yield what the house sends back (session, answer,
        candidates, a refusal) for as long as the context is open: the house ends the feed when it closes. Raises
        HouseRejected when the camera has no WebRTC feed, HouseUnavailable, both on entering."""
        raise HouseUnavailable("no live feed")

    async def live_candidate(self, camera: str, session_id: str, candidate: Candidate) -> None:
        """Hand the browser's `candidate` for the feed `session_id` to the house. Raises HouseRejected when the camera
        has no WebRTC feed, HouseUnavailable."""
        raise HouseUnavailable("no live feed")

    async def detectors(self, cameras: Collection[str]) -> Mapping[str, str]:
        """The event entities that carry the detections of `cameras` (entity ids): each one's entity id to its camera's,
        found by the device they share. Raises HouseUnavailable."""
        raise HouseUnavailable("no detectors")

    async def pan_tilts(self) -> tuple[PanTilt, ...]:
        """The devices that pan or tilt, found by their entities' translation keys, never by a name. Raises
        HouseUnavailable."""
        return ()

    @abstractmethod
    async def events(self, camera: str) -> tuple[Event, ...]:
        """What the camera `camera` (an entity id) has captured, in the order the house lists it (newest first); empty
        when the house keeps none for it (a camera of a platform with no media source). Raises HouseUnavailable."""

    @abstractmethod
    async def event_picture(self, camera: str, event_id: str) -> Preview | None:
        """The preview of the event `event_id` among those `events` lists for `camera`, as the house gives it
        with its title; None when `camera` has no such event or it has no preview. Raises HouseUnavailable."""

    @abstractmethod
    async def history(self, window: Window) -> tuple[Series, ...]:
        """The readings of each of `window.ids` between its start and end. Raises HouseUnavailable."""

    @abstractmethod
    async def logbook(self, window: Window) -> tuple[LogEntry, ...]:
        """The entries between the window's start and end, of its ids when it names any. Raises HouseUnavailable."""

    @abstractmethod
    async def actions(self) -> tuple[ActionInfo, ...]:
        """Every action the house offers. Raises HouseUnavailable."""

    @abstractmethod
    async def perform(self, action: str, ids: tuple[str, ...], data: Mapping[str, Any]) -> Performed:
        """Run `action` (`domain.name`) on the things `ids` with `data`. Raises HouseRejected, HouseUnavailable."""

    @abstractmethod
    async def configs(self, kind: ConfigKind) -> tuple[ConfigItem, ...]:
        """Every automation, script or helper. Raises HouseUnavailable."""

    @abstractmethod
    async def config(self, kind: ConfigKind, config_id: str) -> Mapping[str, Any] | None:
        """One config as the house holds it; None when there is none. Raises HouseUnavailable."""

    @abstractmethod
    async def write_config(self, kind: ConfigKind, config_id: str | None, config: Mapping[str, Any]) -> str:
        """Create (`config_id` None for a helper; an automation or script needs an id) or replace a config; its id.
        Raises HouseRejected (nothing written), HouseUnavailable."""

    @abstractmethod
    async def delete_config(self, kind: ConfigKind, config_id: str) -> bool:
        """Delete a config; False when there was none. Raises HouseUnavailable."""

    @abstractmethod
    async def shown_as(self, kind: ConfigKind, config_id: str) -> str | None:
        """The `thing` an automation or script shows as, waiting for it: one just written appears only once the house
        has reloaded it, so this looks a few times apart (`house.json`); None when it has not appeared. Raises
        HouseUnavailable."""

    @abstractmethod
    async def set_enabled(self, thing: str, enabled: bool) -> None:
        """Turn the automation shown as `thing` on or off. Raises HouseUnavailable."""

    @abstractmethod
    async def create_record(self, kind: RecordKind, fields: Mapping[str, Any]) -> str:
        """Create an area, floor or label; its id. Raises HouseRejected, HouseUnavailable."""

    @abstractmethod
    async def update_record(self, kind: RecordKind, record_id: str, fields: Mapping[str, Any]) -> None:
        """Change the named `fields` of a record and no others. Raises HouseRejected, HouseUnavailable."""

    @abstractmethod
    async def delete_record(self, kind: RecordKind, record_id: str) -> None:
        """Delete a record; for an integration, remove it. Raises HouseRejected, HouseUnavailable."""

    @abstractmethod
    async def diagnostics(self, integration_id: str) -> Mapping[str, Any] | None:
        """What an integration reports about itself and its devices; None when it reports nothing. Raises
        HouseUnavailable."""


class NullHouse(House):
    """No house: nothing is offered, and every call raises HouseUnavailable."""

    def offered(self) -> bool:
        return False

    async def states(self) -> tuple[State, ...]:
        raise HouseUnavailable("no house")

    async def records(self, kind: RecordKind) -> tuple[Record, ...]:
        raise HouseUnavailable("no house")

    async def snapshot(self, camera: str) -> Snapshot | None:
        raise HouseUnavailable("no house")

    async def events(self, camera: str) -> tuple[Event, ...]:
        raise HouseUnavailable("no house")

    async def event_picture(self, camera: str, event_id: str) -> Preview | None:
        raise HouseUnavailable("no house")

    async def history(self, window: Window) -> tuple[Series, ...]:
        raise HouseUnavailable("no house")

    async def logbook(self, window: Window) -> tuple[LogEntry, ...]:
        raise HouseUnavailable("no house")

    async def actions(self) -> tuple[ActionInfo, ...]:
        raise HouseUnavailable("no house")

    async def perform(self, action: str, ids: tuple[str, ...], data: Mapping[str, Any]) -> Performed:
        raise HouseUnavailable("no house")

    async def configs(self, kind: ConfigKind) -> tuple[ConfigItem, ...]:
        raise HouseUnavailable("no house")

    async def config(self, kind: ConfigKind, config_id: str) -> Mapping[str, Any] | None:
        raise HouseUnavailable("no house")

    async def write_config(self, kind: ConfigKind, config_id: str | None, config: Mapping[str, Any]) -> str:
        raise HouseUnavailable("no house")

    async def delete_config(self, kind: ConfigKind, config_id: str) -> bool:
        raise HouseUnavailable("no house")

    async def shown_as(self, kind: ConfigKind, config_id: str) -> str | None:
        raise HouseUnavailable("no house")

    async def set_enabled(self, thing: str, enabled: bool) -> None:
        raise HouseUnavailable("no house")

    async def create_record(self, kind: RecordKind, fields: Mapping[str, Any]) -> str:
        raise HouseUnavailable("no house")

    async def update_record(self, kind: RecordKind, record_id: str, fields: Mapping[str, Any]) -> None:
        raise HouseUnavailable("no house")

    async def delete_record(self, kind: RecordKind, record_id: str) -> None:
        raise HouseUnavailable("no house")

    async def diagnostics(self, integration_id: str) -> Mapping[str, Any] | None:
        raise HouseUnavailable("no house")


async def has_action(house: House, name: str) -> bool | None:
    """Whether the house offers the action `name` (`domain.name`); None when that cannot be told: no house, out of
    reach, a name that is not `domain.name`, or a house that lists no actions at all, which no working one does."""
    domain, _, action = name.partition(".")
    if not domain or not action or "." in action:
        return None
    try:
        offered = await house.actions()
    except HouseUnavailable:
        return None
    return any(a.name == name for a in offered) if offered else None
