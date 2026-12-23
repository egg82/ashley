"""The hallway tablet's glance: who of the household is home, by first name, how the household writes its clock, the
weather and the list it picked.
Who is home is shown to whoever stands in the hallway, which is a house's own knowledge; nothing else about anyone is.
The calendar is today's and tomorrow's events of the calendars the household listed, title and time only, read on each
glance (the page reads on a timer) through `Calendar`; reminders have no source yet, so the route says so rather than
showing any.
The list (`shared_list`) is the one a person picked, its open items only and never who added one; only the kiosk reads
it, and it goes to no prompt.
The weather is read through `Weather` beside the others and given up on after `WEATHER_WAIT_S`, so a source that hangs
costs the glance no more than that and takes nothing else with it.

Logs `kiosk.people_unavailable` when the household could not be read; who is home is never logged (Presence logs its
count), nor is an event's title (Calendar logs its count)."""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ... import logs, services
from ...people.model import Clock, Household
from ...people.people import People, PeopleUnavailable
from ...senses.calendar import Calendar, CalendarEvent
from ...senses.presence import Place, Presence
from ...weather.model import Condition, Forecast, NotConnected, Unit, WeatherUnavailable
from ...weather.weather import Weather
from .glance_reads import picked_list

log = logging.getLogger("ashley.channels.kiosk")


MAX_EVENTS = 8
MAX_HOURS = 12
WEATHER_WAIT_S = 3.0
MAX_ITEMS = 8
LIST_WAIT_S = 3.0


@dataclass(frozen=True)
class GlanceEvent:
    """One event on the household's wall clock: `at` is `HH:MM`, None for an all-day event and for one that began before
    today, which is on today. `until_time` is `HH:MM` when such a timed event ends today, else None."""

    title: str
    day: Literal["today", "tomorrow"]
    at: str | None
    until_time: str | None = None


Agenda = tuple[GlanceEvent, ...] | Literal["not_connected", "unknown"]


@dataclass(frozen=True)
class GlanceHour:
    """One hour ahead, `wall_time` its start as `HH:MM` on the household's wall clock."""

    wall_time: str
    temperature: float | None
    condition: Condition | None
    rain_chance: int | None


@dataclass(frozen=True)
class GlanceWeather:
    """The weather read at `read_at`, and the `hours` yet to start, at most `MAX_HOURS`."""

    temperature: float | None
    temperature_unit: Unit | None
    condition: Condition | None
    read_at: datetime
    hours: tuple[GlanceHour, ...]


Sky = GlanceWeather | Literal["not_connected", "unknown"]


@dataclass(frozen=True)
class Away:
    """A person known not to be home: `place` is the name of the household's zone they are in, None when they are in
    none. Only a person's own screens carry it; the hallway tablet shows who is home alone."""

    name: str
    place: str | None


@dataclass(frozen=True)
class Glance:
    """`home` is the names of the household's people who are home, ordered by person id; empty when everyone known is
    away, None when it cannot be known (Presence answered unknown, or the household could not be read). `locale` and
    `clock` are the household's (`Household`), None when it could not be read. `calendar` is today's and tomorrow's
    events in order, at most `MAX_EVENTS`; `not_connected` when the household lists no calendar, `unknown` when they
    could not be read. `weather` is `not_connected` when the household has picked no weather source, `unknown` when the one
    it picked could not be read. `away` is the mapped people who are not home, ordered by person id, None when `home` is."""

    home: tuple[str, ...] | None
    locale: str | None
    clock: Clock | None
    calendar: Agenda = "unknown"
    away: tuple[Away, ...] | None = None
    weather: Sky = "unknown"


@dataclass(frozen=True)
class SharedList:
    """The first `MAX_ITEMS` open items of the picked list, `more` counting the open ones left out."""

    title: str
    items: tuple[str, ...]
    more: int


Listing = SharedList | Literal["not_connected", "not_picked", "unknown"]


async def shared_list(household_id: int) -> Listing:
    read = await picked_list(household_id, LIST_WAIT_S)
    if isinstance(read, str):
        return read
    return SharedList(read.title, read.open_items[:MAX_ITEMS], max(0, len(read.open_items) - MAX_ITEMS))


async def glance(household_id: int, now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> Glance:
    try:
        household = await services.get(People).household(household_id)
    except PeopleUnavailable:
        logs.warning(log, "kiosk.people_unavailable", household=household_id)
        return Glance(None, None, None)
    if household is None:
        return Glance(None, None, None)
    (home, away), agenda, sky = await asyncio.gather(
        _presence(household), _agenda(household, now()), _weather(household, now()))
    return Glance(home, household.locale, household.clock, agenda, away, sky)


async def _presence(household: Household) -> tuple[tuple[str, ...] | None, tuple[Away, ...] | None]:
    placed = await services.get(Presence).where(household.id)
    if placed is None:
        return None, None
    home = tuple(p.name for p in household.people if placed.get(p.id, Place("away")).kind == "home")
    away = tuple(Away(p.name, placed[p.id].zone) for p in household.people if p.id in placed and placed[p.id].kind != "home")
    return home, away


async def _agenda(household: Household, now: datetime) -> Agenda:
    try:
        zone = ZoneInfo(household.timezone)
    except ZoneInfoNotFoundError:
        return "unknown"
    today = now.astimezone(zone).date()
    start = datetime.combine(today, time.min, zone)
    read = await services.get(Calendar).events(household.id, start, datetime.combine(today + timedelta(days=2), time.min, zone))
    if isinstance(read, str):
        return read
    shown = sorted((e for e in (_event(e, today, zone) for e in read) if e is not None), key=lambda e: e[0])
    return tuple(e[1] for e in shown[:MAX_EVENTS])


async def _weather(household: Household, now: datetime) -> Sky:
    try:
        async with asyncio.timeout(WEATHER_WAIT_S):
            found = await services.get(Weather).forecast(household.id)
    except NotConnected:
        return "not_connected"
    except WeatherUnavailable:
        return "unknown"
    except TimeoutError:
        logs.warning(log, "kiosk.weather_slow", household=household.id, waited_s=WEATHER_WAIT_S)
        return "unknown"
    try:
        zone = ZoneInfo(household.timezone)
    except ZoneInfoNotFoundError:
        return "unknown"
    return _sky(found, now, zone)


def _sky(found: Forecast, now: datetime, zone: ZoneInfo) -> GlanceWeather:
    ahead = sorted((h for h in found.hours if h.at > now), key=lambda h: h.at)
    hours = tuple(GlanceHour(h.at.astimezone(zone).strftime("%H:%M"), h.temperature, h.condition, h.rain_chance)
                  for h in ahead[:MAX_HOURS])
    return GlanceWeather(found.temperature, found.unit, found.condition, found.read_at, hours)


def _local(moment: datetime, zone: ZoneInfo) -> datetime:
    return (moment.replace(tzinfo=zone) if moment.tzinfo is None else moment).astimezone(zone)


def _event(event: CalendarEvent, today: date, zone: ZoneInfo) -> tuple[tuple[date, int, str], GlanceEvent] | None:
    """The event as the glance shows it, under its place in the order: each day's all-day ones, then those under way
    until a time today by when they end, then the rest by when they start."""
    local = _local(event.start, zone) if isinstance(event.start, datetime) else event.start
    began = local.date() if isinstance(local, datetime) else local
    day = max(began, today)
    if day > today + timedelta(days=1):
        return None
    at = local.strftime("%H:%M") if isinstance(local, datetime) and began >= today else None
    until_time = None
    if isinstance(local, datetime) and began < today and isinstance(event.end, datetime):
        end = _local(event.end, zone)
        if end <= datetime.combine(today, time.min, zone):
            return None
        if end.date() == today:
            until_time = end.strftime("%H:%M")
    seen = GlanceEvent(event.title, "today" if day == today else "tomorrow", at, until_time)
    return (day, 2 if at else 1 if until_time else 0, at or until_time or ""), seen
