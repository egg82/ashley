"""The wire shape of the kiosk's glance."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from ..channels.kiosk.glance import Listing, Sky
from ..weather.model import Condition, Unit


class KioskEvent(BaseModel):
    """One calendar event on the household's wall clock: `time` is `HH:MM`, null for an all-day event and for one that
    began before today. `until_time` is the `HH:MM` such a timed event ends today, null otherwise: with both null it
    holds for the whole of its day."""

    title: str
    day: Literal["today", "tomorrow"]
    time: str | None
    until_time: str | None


class KioskHour(BaseModel):
    """One hour ahead: `wall_time` is its start as `HH:MM` on the household's wall clock, `rain_chance` a percentage,
    null when the source gives none."""

    wall_time: str
    temperature: float | None
    condition: Condition | None
    rain_chance: int | None


class KioskWeather(BaseModel):
    """The weather as it was read at `read_at`. `condition` is null when the source's word is none of these;
    `temperature_unit` is null with no temperature; `hours` are those yet to start."""

    temperature: float | None
    temperature_unit: Unit | None
    condition: Condition | None
    read_at: datetime
    hours: list[KioskHour]


def weather_of(sky: Sky) -> KioskWeather | None:
    """The wire shape of the glance's weather; None when there is none to show."""
    if isinstance(sky, str):
        return None
    return KioskWeather(temperature=sky.temperature, temperature_unit=sky.temperature_unit, condition=sky.condition,
                        read_at=sky.read_at, hours=[
                            KioskHour(wall_time=h.wall_time, temperature=h.temperature, condition=h.condition,
                                      rain_chance=h.rain_chance) for h in sky.hours])


class KioskList(BaseModel):
    """The to-do list a person picked for the tablet: its name, the text of its first open items, written by whoever may
    add to it, and `more_open`, how many open ones are left out."""

    title: str
    open_items: list[str]
    more_open: int


def list_of(listing: Listing) -> KioskList | None:
    """The wire shape of the glance's list; None when there is none to show."""
    if isinstance(listing, str):
        return None
    return KioskList(title=listing.title, open_items=list(listing.items), more_open=listing.more)


class KioskGlance(BaseModel):
    """What the kiosk shows at a glance, shared things only. `home` is the first names of the household's people who
    are home: empty when everyone known is away, null when it cannot be known. `not_connected` names the glance's
    sources that have nothing behind them yet, which the page shows as not connected, never with sample data.
    `locale` (BCP 47) and `clock` are how the household writes dates and times, null when the household could not be
    read; the time itself is the tablet's own. `calendar` is today's and tomorrow's events of the calendars the household
    listed, in order, title and time only; empty when there are none, null when they could not be read or `calendar` is
    in `not_connected`. `weather_connected` is false when the household has picked no weather source; `weather` is
    null then, and also when the one it picked could not be read. `shared_list` is null unless `shared_list_state` is
    `shown`: `not_picked` until a person picks a list, `not_connected` with no to-do source, `unknown` when the picked
    one could not be read."""

    home: list[str] | None
    not_connected: list[Literal["calendar", "reminders"]]
    locale: str | None
    clock: Literal["12h", "24h"] | None
    calendar: list[KioskEvent] | None
    weather: KioskWeather | None
    weather_connected: bool
    shared_list: KioskList | None
    shared_list_state: Literal["shown", "not_picked", "not_connected", "unknown"]
