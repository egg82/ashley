"""A Google account's calendars behind the Calendars port: the listing of them as resources of the connection
(`ashley.connections.listers`), and their events (`ashley.calendars.source.EventSource`). Only here and in
`google_shapes` are Google's field names read. A connection granted without the calendar scope lists no calendar and is
not asked for one. Nothing here marks a connection as needing its person, and no log carries a title, an address or a
calendar id."""

import asyncio
import logging
from collections.abc import Sequence
from datetime import date, datetime, time
from urllib.parse import quote

from .. import logs, services
from ..connections import answered
from ..connections.connections import ConnectionsUnavailable
from ..connections.kinds import ResourcesUnavailable
from ..connections.model import Connection, Listed, Opened
from ..connections.oauth import OAuthUnavailable
from ..connections.renewal import NeedsReconnect, Renewal
from .google_config import GoogleCalendarConfig
from .google_shapes import CalendarEntry, CalendarList, EventList, EventShape, Moment
from .google_wire import GoogleWire, NoSuchCalendar
from .model import Calendar, CalendarsFailed, Event
from .source import EventSource

log = logging.getLogger("ashley.calendars")

NAME = "google"
_SCOPES = ("/auth/calendar.readonly", "/auth/calendar")
_REF_CHARS = 200
"""The longest ref a stored resource may have (`connection_resources`)."""


def _granted(connection: Connection) -> bool:
    return any(s.endswith(_SCOPES) for s in connection.scopes)


async def _token(connection: Connection) -> str:
    try:
        token = await services.get(Renewal).access_token(connection.id, connection.household_id, connection.person_id)
    except NeedsReconnect:
        raise CalendarsFailed("refused") from None
    except (OAuthUnavailable, ConnectionsUnavailable) as e:
        raise CalendarsFailed("unreachable") from e
    if token is None:
        raise CalendarsFailed("refused")
    return token


class GoogleCalendars(EventSource):
    def __init__(self, wire: GoogleWire, config: GoogleCalendarConfig) -> None:
        self._wire = wire
        self._config = config

    async def listing(self, opened: Opened) -> tuple[Listed, ...]:
        """The calendars whose events the account may read. Raises ResourcesUnavailable."""
        if not _granted(opened.connection):
            return ()
        try:
            entries = await self._entries(await _token(opened.connection))
        except (CalendarsFailed, NoSuchCalendar) as e:
            raise ResourcesUnavailable(e.reason if isinstance(e, CalendarsFailed) else "unrecognised") from None
        await answered.record(opened.connection.id)
        return tuple(Listed(c.id, "calendar", self._text(c.summaryOverride) or self._text(c.summary) or "Untitled calendar")
                     for c in entries if c.accessRole != "freeBusyReader" and 0 < len(c.id) <= _REF_CHARS)

    async def _entries(self, token: str) -> list[CalendarEntry]:
        found: list[CalendarEntry] = []
        params: dict[str, str | int] = {"maxResults": self._config.list_page_size}
        for _ in range(self._config.list_pages):
            page = await self._wire.get(token, "/users/me/calendarList", params, CalendarList)
            found += page.items
            if not page.nextPageToken:
                return found
            params["pageToken"] = page.nextPageToken
        raise CalendarsFailed("unrecognised")   # a part of the list would drop the rest from the store

    async def events(self, opened: Opened, calendars: tuple[Calendar, ...], start: datetime,
                     end: datetime) -> tuple[Event, ...]:
        return (await self.read(opened, calendars, start, end))[1]

    async def read(self, opened: Opened, calendars: tuple[Calendar, ...], start: datetime,
                   end: datetime) -> tuple[tuple[Calendar, ...], tuple[Event, ...]]:
        """A calendar Google no longer has is in neither; CalendarsFailed when that is every one of them, and for any
        other failure of any one."""
        token = await _token(opened.connection)
        gate = asyncio.Semaphore(self._config.parallel)

        async def one(calendar: Calendar) -> list[Event] | None:
            async with gate:
                try:
                    return await self._events(token, calendar.id, start, end)
                except NoSuchCalendar:
                    return None

        got = await asyncio.gather(*(one(c) for c in calendars), return_exceptions=True)
        for failure in got:
            if isinstance(failure, BaseException):
                raise failure
        held = [(c, events) for c, events in zip(calendars, got, strict=True) if isinstance(events, list)]
        if len(held) < len(calendars):
            logs.warning(log, "calendar.gone", connection=opened.connection.id, count=len(calendars) - len(held))
        if calendars and not held:
            raise CalendarsFailed("refused")
        await answered.record(opened.connection.id)
        return tuple(c for c, _ in held), tuple(e for _, events in held for e in events)

    async def _events(self, token: str, calendar: str, start: datetime, end: datetime) -> list[Event]:
        path = f"/calendars/{quote(calendar, safe='')}/events"
        params: dict[str, str | int] = {"timeMin": start.isoformat(), "timeMax": end.isoformat(), "singleEvents": "true",
                                        "orderBy": "startTime", "maxResults": self._config.event_page_size}
        found: list[Event] = []
        for _ in range(self._config.event_pages):
            page = await self._wire.get(token, path, params, EventList)
            found += self._parsed(page.items, calendar, start, end)
            if not page.nextPageToken:
                break
            params["pageToken"] = page.nextPageToken
        return found

    def _parsed(self, items: Sequence[EventShape], calendar: str, start: datetime, end: datetime) -> list[Event]:
        """The events of `items` that overlap [`start`, `end`), the cancelled and the declined left out."""
        out: list[Event] = []
        for row in items:
            if row.status == "cancelled" or any(a.self and a.responseStatus == "declined" for a in row.attendees):
                continue
            first = _moment(row.start)
            if first is None:
                raise CalendarsFailed("unrecognised")
            last = None if row.endTimeUnspecified else _moment(row.end)
            at = _instant(first, start)
            if at >= end or (at < start if last is None else _instant(last, start) <= start):
                continue
            out.append(Event(self._text(row.summary), first, last, not isinstance(first, datetime),
                             self._text(row.location), calendar))
        return out

    def _text(self, value: str | None) -> str | None:
        return None if value is None else value.strip()[:self._config.text_chars] or None


def _instant(value: date | datetime, window: datetime) -> datetime:
    """An all-day date is its midnight in the window's zone."""
    return value if isinstance(value, datetime) else datetime.combine(value, time.min, window.tzinfo)


def _moment(value: Moment | None) -> date | datetime | None:
    """An aware datetime, or an all-day event's date; None when `value` is neither."""
    if value is None:
        return None
    try:
        if value.dateTime is not None:
            found = datetime.fromisoformat(value.dateTime)
            return found if found.tzinfo is not None else None
        return None if value.date is None else date.fromisoformat(value.date)
    except ValueError:
        return None
