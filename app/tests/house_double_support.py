"""An in-memory `House` for tests of her house tools: states, records, configs and actions held in dicts, every change
noted in `done`, and `down` making every call raise HouseUnavailable. Nothing here is Home Assistant's own shape."""

import asyncio
from collections.abc import AsyncGenerator, AsyncIterator, Collection, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from ashley.cameras.model import Candidate, LiveConfig, LiveSignal
from ashley.home_assistant.house import (ActionInfo, ConfigItem, ConfigKind, Event, House, HouseRejected, HouseUnavailable,
                                         LogEntry, PanTilt, Performed, Preview, Reading, Record, RecordKind, Snapshot, Series, State, Window)

NOW = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)


def state(entity_id: str, name: str, value: str, area: str | None = None, aliases: tuple[str, ...] = (),
          area_aliases: tuple[str, ...] = (), featured: bool = True, **attributes: object) -> State:
    return State(entity_id, name, value, entity_id.split(".", 1)[0], area, attributes, NOW, aliases, area_aliases, featured)


@dataclass
class MemoryHouse(House):
    things: list[State] = field(default_factory=list[State])
    records_of: dict[str, list[Record]] = field(default_factory=dict[str, list[Record]])
    configs_of: dict[str, dict[str, dict[str, Any]]] = field(default_factory=dict[str, dict[str, dict[str, Any]]])
    catalogue: list[ActionInfo] = field(default_factory=list[ActionInfo])
    readings: dict[str, list[Reading]] = field(default_factory=dict[str, list[Reading]])
    entries: list[LogEntry] = field(default_factory=list[LogEntry])
    reports: dict[str, dict[str, Any]] = field(default_factory=dict[str, dict[str, Any]])
    returns: dict[str, dict[str, Any]] = field(default_factory=dict[str, dict[str, Any]])
    stills: dict[str, Snapshot | None] = field(default_factory=dict[str, Snapshot | None])
    captured: dict[str, list[Event]] = field(default_factory=dict[str, list[Event]])
    detector_of: dict[str, str] = field(default_factory=dict[str, str])
    previews: dict[tuple[str, str], Snapshot] = field(default_factory=dict[tuple[str, str], Snapshot])
    live_script: list[LiveSignal] = field(default_factory=list[LiveSignal])
    live_cfg: LiveConfig = LiveConfig((), None)
    no_live: frozenset[str] = frozenset()
    offers: list[tuple[str, str]] = field(default_factory=list[tuple[str, str]])
    candidates: list[tuple[str, str, Candidate]] = field(default_factory=list[tuple[str, str, Candidate]])
    live_open: int = 0
    live_closed: int = 0
    down: bool = False
    refuse: str | None = None
    done: list[tuple[str, str, str, tuple[str, ...], Mapping[str, Any]]] = field(
        default_factory=list[tuple[str, str, str, tuple[str, ...], Mapping[str, Any]]])
    reads: int = 0
    turning: list[PanTilt] = field(default_factory=list[PanTilt])

    def _up(self) -> None:
        self.reads += 1
        if self.down:
            raise HouseUnavailable("down")

    def _may(self) -> None:
        self._up()
        if self.refuse is not None:
            raise HouseRejected(self.refuse)

    def offered(self) -> bool:
        return True

    async def states(self) -> tuple[State, ...]:
        self._up()
        return tuple(self.things)

    async def records(self, kind: RecordKind) -> tuple[Record, ...]:
        self._up()
        return tuple(self.records_of.get(kind, ()))

    async def snapshot(self, camera: str) -> Snapshot | None:
        self._up()
        return self.stills.get(camera)

    async def pan_tilts(self) -> tuple[PanTilt, ...]:
        self._up()
        return tuple(self.turning)

    async def events(self, camera: str) -> tuple[Event, ...]:
        self._up()
        return tuple(self.captured.get(camera, ()))

    async def detectors(self, cameras: Collection[str]) -> Mapping[str, str]:
        self._up()
        return {e: c for e, c in self.detector_of.items() if c in cameras}

    async def event_picture(self, camera: str, event_id: str) -> Preview | None:
        self._up()
        found = next((e for e in self.captured.get(camera, ()) if e.id == event_id), None)
        shown = self.previews.get((camera, event_id))
        return None if found is None or shown is None else Preview(found.title, shown)

    async def live_config(self, camera: str) -> LiveConfig:
        self._up()
        if camera in self.no_live:
            raise HouseRejected("no WebRTC")
        return self.live_cfg

    def live_feed(self, camera: str, offer: str) -> AbstractAsyncContextManager[AsyncIterator[LiveSignal]]:
        return self._live_feed(camera, offer)

    @asynccontextmanager
    async def _live_feed(self, camera: str, offer: str) -> AsyncGenerator[AsyncIterator[LiveSignal]]:
        self._up()
        if camera in self.no_live:
            raise HouseRejected("no WebRTC")
        self.offers.append((camera, offer))
        self.live_open += 1

        async def signals() -> AsyncIterator[LiveSignal]:
            for signal in self.live_script:
                yield signal
            await asyncio.Event().wait()

        try:
            yield signals()
        finally:
            self.live_closed += 1

    async def live_candidate(self, camera: str, session_id: str, candidate: Candidate) -> None:
        self._up()
        if camera in self.no_live:
            raise HouseRejected("no WebRTC")
        self.candidates.append((camera, session_id, candidate))

    async def history(self, window: Window) -> tuple[Series, ...]:
        self._up()
        return tuple(Series(i, tuple(self.readings.get(i, ()))) for i in window.ids)

    async def logbook(self, window: Window) -> tuple[LogEntry, ...]:
        self._up()
        return tuple(e for e in self.entries if not window.ids or e.id in window.ids)

    async def actions(self) -> tuple[ActionInfo, ...]:
        self._up()
        return tuple(self.catalogue)

    async def perform(self, action: str, ids: tuple[str, ...], data: Mapping[str, Any]) -> Performed:
        self._may()
        self.done.append(("perform", "action", action, ids, dict(data)))
        return Performed(tuple(s for s in self.things if s.id in ids), self.returns.get(action))

    async def configs(self, kind: ConfigKind) -> tuple[ConfigItem, ...]:
        self._up()
        return tuple(ConfigItem(i, str(c.get("alias", c.get("name", i)))) for i, c in self.configs_of.get(kind, {}).items())

    async def config(self, kind: ConfigKind, config_id: str) -> Mapping[str, Any] | None:
        self._up()
        return self.configs_of.get(kind, {}).get(config_id)

    async def write_config(self, kind: ConfigKind, config_id: str | None, config: Mapping[str, Any]) -> str:
        self._may()
        made = config_id or f"{config.get('type', kind)}:new"
        self.configs_of.setdefault(kind, {})[made] = dict(config)
        self.done.append(("write", kind, made, (), dict(config)))
        return made

    async def delete_config(self, kind: ConfigKind, config_id: str) -> bool:
        self._may()
        found = self.configs_of.get(kind, {}).pop(config_id, None) is not None
        self.done.append(("delete", kind, config_id, (), {}))
        return found

    async def shown_as(self, kind: ConfigKind, config_id: str) -> str | None:
        self._up()
        return f"{kind}.{config_id}" if config_id in self.configs_of.get(kind, {}) else None

    async def set_enabled(self, thing: str, enabled: bool) -> None:
        self._may()
        self.done.append(("set_enabled", "automation", thing, (), {"enabled": enabled}))

    async def create_record(self, kind: RecordKind, fields: Mapping[str, Any]) -> str:
        self._may()
        made = f"{kind}_new"
        self.records_of.setdefault(kind, []).append(Record(kind, made, str(fields.get("name", "")), dict(fields)))
        self.done.append(("create", kind, made, (), dict(fields)))
        return made

    async def update_record(self, kind: RecordKind, record_id: str, fields: Mapping[str, Any]) -> None:
        self._may()
        self.done.append(("update", kind, record_id, (), dict(fields)))

    async def delete_record(self, kind: RecordKind, record_id: str) -> None:
        self._may()
        self.records_of[kind] = [r for r in self.records_of.get(kind, []) if r.id != record_id]
        self.done.append(("delete", kind, record_id, (), {}))

    async def diagnostics(self, integration_id: str) -> Mapping[str, Any] | None:
        self._up()
        return self.reports.get(integration_id)


def ago(minutes: int) -> datetime:
    """The moment `minutes` whole minutes before now, plus half a minute, so `ago_min` reads exactly `minutes`."""
    return datetime.now(UTC) - timedelta(minutes=minutes, seconds=30)
