"""One service's calendars, behind the Calendars port: the adapter contract. An adapter reads only; the router
(`ashley.calendars.routed`) chooses which connections are asked."""

from abc import ABC, abstractmethod
from datetime import datetime

from ..connections.model import Opened
from .model import Calendar, Event


class EventSource(ABC):
    """An adapter whose calendars are resources of the connection, listed and gated as those are
    (`ashley.connections.resources`): it is only asked for the events of calendars the turn may read."""

    @abstractmethod
    async def events(self, opened: Opened, calendars: tuple[Calendar, ...], start: datetime,
                     end: datetime) -> tuple[Event, ...]:
        """The events of `calendars` that overlap [`start`, `end`), both aware, in no particular order: each starts
        before `end` and ends after `start`, so one already running at `start` is among them. An all-day event's `end`
        is the day after its last; one with no end counts by its start alone. Raises CalendarsFailed."""

    async def read(self, opened: Opened, calendars: tuple[Calendar, ...], start: datetime,
                   end: datetime) -> tuple[tuple[Calendar, ...], tuple[Event, ...]]:
        """The calendars of `calendars` that were read, with their `events`: an adapter whose service can say one of
        them is gone leaves it out. Raises CalendarsFailed."""
        return calendars, await self.events(opened, calendars, start, end)


class CalendarSource(EventSource):
    """An adapter that names its calendars itself, open to every turn of the household that holds the connection."""

    @abstractmethod
    async def calendars(self, opened: Opened) -> tuple[Calendar, ...]:
        """The calendars the connection reaches. Raises CalendarsFailed."""
