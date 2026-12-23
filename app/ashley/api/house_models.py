"""The wire models of a person's house routes (`api.house`)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .kiosk_glance_models import KioskEvent, KioskWeather


class HouseFix(BaseModel):
    """A thing in the house that needs the person and the one action that clears it, always the safe direction: a lock
    that is `unlocked` is cleared by `lock.lock`, a door, garage or gate cover that is `open` by `cover.close_cover`.
    `name` is what the household calls it."""

    entity_id: str
    name: str
    problem: Literal["unlocked", "open"]
    action: Literal["lock.lock", "cover.close_cover"]


class AttentionFixRequest(BaseModel):
    """The tap on a fix: the thing and the action. Any other action is refused by the schema, so unlocking and opening
    cannot be asked of this route."""

    model_config = ConfigDict(extra="forbid")

    entity_id: str = Field(min_length=3, max_length=100)
    action: Literal["lock.lock", "cover.close_cover"]


class HouseAttention(BaseModel):
    """What needs the person, each null when it cannot be read today and never false for that: `waiting_on_you` is how
    many of their open works only they can move (`GET /api/work`); `printer_faults` how many printers report a fault, null
    too when the household has no printing manager; `house_unreadable` whether the house did not answer, null when the
    household has no house. `fixes` is what in the house needs them and the action that clears each, null whenever
    `house_unreadable` is not false."""

    waiting_on_you: int | None
    printer_faults: int | None
    house_unreadable: bool | None
    fixes: list[HouseFix] | None


class HouseAway(BaseModel):
    """A person who is not home. `place` is the name of the household's own Home Assistant zone they are in, as the
    household named it, null when they are in none of them (plain away); never coordinates."""

    name: str
    place: str | None


class HouseGlance(BaseModel):
    """The house at a glance for a signed-in person. `home` is the first names of the household's people who are home:
    empty when everyone known is away, null when it cannot be known. `away` is the mapped people who are not home, each with
    the zone they are in, null when `home` is. `calendar` is today's and tomorrow's events as the
    kiosk's glance gives them, null when they could not be read or `calendar_connected` is false (the household lists no
    calendar). `weather` and `weather_connected` are as the kiosk's glance gives them."""

    home: list[str] | None
    away: list[HouseAway] | None
    needs_attention: HouseAttention
    calendar: list[KioskEvent] | None
    calendar_connected: bool
    weather: KioskWeather | None
    weather_connected: bool


class HousePrinter(BaseModel):
    """One of the household's printers as its card shows it. `printer_id` is the printing manager's id for it (what
    `BroughtUp.ref` names), `name` what the household calls it, `printer_model` its model when known, `online` whether
    the manager can reach it. `state` is the printer's own word for what it is doing (`RUNNING`, `IDLE`, `PAUSE`,
    `FINISH`, `FAILED`), null when it says nothing, which is never idle. `print_name` is the print it is on, `percent` how
    far along (0 to 100), `minutes_left`, `layer` and `layers` where it is in it, each null with no print or when the
    printer does not say. `problems` are the faults it reports now, each its text or else its code."""

    printer_id: str
    name: str
    printer_model: str | None
    online: bool
    state: str | None
    print_name: str | None
    percent: float | None
    minutes_left: int | None
    layer: int | None
    layers: int | None
    problems: list[str]


class HousePrinters(BaseModel):
    """The household's printers for a signed-in person: empty when it has no printing manager, null when they cannot be
    read now (or there are more than one read holds), so a printer missing from them is unknown, never gone."""

    printers: list[HousePrinter] | None
