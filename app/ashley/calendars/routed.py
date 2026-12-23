"""The Calendars port wired: every connection serving `calendar` (`ashley.connections.ports.opened_all`, which honours
the household's switches) is read by the adapter of its kind, and what they hold is combined, each calendar labelled
with its source. A connection of a kind with no adapter is skipped.
Where a kind's calendars are resources of the connection (`listed`), the resource gate says which of them the turn may read
(`ashley.connections.ports.reached`), and nothing else is asked for or named; a source that fails is `unread`, so one service
being down never hides the others, nor reads as an empty calendar. A calendar two connections reach is shown once."""

import logging
import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from .. import logs, services
from ..connections import ports
from ..connections.connections import Connections, ConnectionsUnavailable
from ..connections.model import Opened, Resource
from ..connections.resources import Use
from .calendars import Calendars
from .model import Agenda, Calendar, CalendarsFailed, CalendarsUnavailable, Event, NotConnected
from .source import CalendarSource, EventSource

log = logging.getLogger("ashley.calendars")


@dataclass(frozen=True)
class _Serving:
    """A connection to read: `calendars` are the ones the turn may read, None where its adapter names them."""

    opened: Opened
    calendars: tuple[Calendar, ...] | None


def _once(found: list[_Serving]) -> list[_Serving]:
    """A calendar two connections of one kind reach is kept on one of them: the first where it is shared, else the
    first. A connection left with none is not asked."""
    kept: dict[tuple[str, str], tuple[int, Calendar]] = {}
    for one in found:
        for calendar in one.calendars or ():
            key = (calendar.source, calendar.id)
            if key not in kept or (kept[key][1].visibility != "shared" and calendar.visibility == "shared"):
                kept[key] = (one.opened.connection.id, calendar)
    chosen = [_Serving(o.opened, tuple(c for c in o.calendars or ()
                                       if kept[(c.source, c.id)][0] == o.opened.connection.id)) for o in found]
    return [one for one in chosen if one.calendars]


def _calendar(opened: Opened, resource: Resource) -> Calendar:
    connection = opened.connection
    shared = resource.shared or connection.person_id is None
    return Calendar(resource.ref, resource.name, connection.kind, connection.id, "shared" if shared else "private")


class RoutedCalendars(Calendars):
    def __init__(self, adapters: Mapping[str, CalendarSource], listed: Mapping[str, EventSource] | None = None) -> None:
        """`adapters` and `listed` are by connection kind, a kind in one of them alone."""
        self._adapters = dict(adapters)
        self._listed = {} if listed is None else dict(listed)

    async def _serving(self, use: Use) -> list[_Serving]:
        connections = services.get(Connections)
        try:
            found = [_Serving(o, None) for o in await ports.opened_all(connections, "calendar", use.household_id)
                     if o.connection.kind in self._adapters]
            if self._listed:
                found += _once([_Serving(r.opened, tuple(_calendar(r.opened, one) for one in r.resources))
                                for r in await ports.reached(connections, "calendar", use, "calendar")
                                if r.opened.connection.kind in self._listed])
        except ConnectionsUnavailable as e:
            raise CalendarsUnavailable from e
        return found

    async def connected(self, use: Use) -> bool:
        return bool(await self._serving(use))

    async def _read(self, one: _Serving, start: datetime, end: datetime,
                    only: tuple[str, ...] | None) -> tuple[tuple[Calendar, ...], tuple[Event, ...]]:
        kind = one.opened.connection.kind
        found = await self._adapters[kind].calendars(one.opened) if one.calendars is None else one.calendars
        chosen = tuple(c for c in found if only is None or c.id in only)
        source = self._adapters[kind] if one.calendars is None else self._listed[kind]
        return await source.read(one.opened, chosen, start, end) if chosen else ((), ())

    async def agenda(self, use: Use, start: datetime, end: datetime,
                     only: tuple[str, ...] | None = None) -> Agenda:
        began = time.monotonic()
        serving = await self._serving(use)
        if not serving:
            raise NotConnected
        calendars: list[Calendar] = []
        events: list[Event] = []
        unread: list[str] = []
        for one in serving:
            kind = one.opened.connection.kind
            try:
                chosen, happening = await self._read(one, start, end, only)
            except CalendarsFailed as e:
                logs.warning(log, "calendar.unread", source=kind, connection=one.opened.connection.id, reason=e.reason)
                unread.append(kind)
                continue
            calendars.extend(chosen)
            events.extend(happening)
        logs.info(log, "calendar.read", sources=len(serving), calendars=len(calendars), events=len(events),
                  unread=len(unread), duration_ms=int((time.monotonic() - began) * 1000))
        return Agenda(tuple(calendars), tuple(events), tuple(unread))
