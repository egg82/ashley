"""The weather port over Home Assistant's adapter, against an in-memory house whose bodies are shaped as
https://www.home-assistant.io/integrations/weather/ gives them: nothing is read until a person picks an entity; an
unknown condition is unknown; a picked entity that cannot be read says so; and the glance shows the hours from the one
under way on the household's clock, without a slow source holding back the rest."""

import asyncio
from collections.abc import Generator, Mapping
from datetime import UTC, datetime

import pytest
from ashley import services
from ashley.channels.kiosk import glance as glance_module
from ashley.channels.kiosk.glance import Glance, GlanceHour, GlanceWeather, glance
from ashley.connections.connections import Connections
from ashley.connections.model import Port
from ashley.connections.settings import SettingValues
from ashley.connections.settings_read import NullSettingsReader, SettingsReader
from ashley.home_assistant.homes import Homes
from ashley.home_assistant.weather import NAME, HaWeather
from ashley.people.people import People
from ashley.senses.presence import Presence
from ashley.services import Service
from ashley.weather.model import Forecast, NotConnected, WeatherUnavailable
from ashley.weather.routed import RoutedWeather
from ashley.weather.weather import Weather
from homes_support import AnyHousehold
from house_double_support import MemoryHouse, state
from money_support import HeldConnections
from respond_support import HOME, FakePeople, FakePresence

NOW = datetime(2026, 11, 13, 20, 30, tzinfo=UTC)
ENTITY = "weather.zq_yard"
_SERVICES: tuple[type[Service], ...] = (Connections, Homes, SettingsReader, Weather, People, Presence)


class Switches(NullSettingsReader):
    def __init__(self, values: SettingValues) -> None:
        self.values, self.off = values, frozenset[str]()

    async def of(self, household_id: int, port: Port) -> SettingValues:
        return self.values

    async def ports_off(self, household_id: int) -> Mapping[int, frozenset[str]]:
        return {1: self.off} if self.off else {}


def _hour(at: str, condition: str, **more: object) -> dict[str, object]:
    return {"datetime": at, "condition": condition, "temperature": 6.0, **more}


@pytest.fixture
def house() -> Generator[MemoryHouse]:
    made = MemoryHouse()
    made.things = [state(ENTITY, "Yard", "partlycloudy", temperature=7.4, temperature_unit="°C", supported_features=2)]
    made.returns["weather.get_forecasts"] = {ENTITY: {"forecast": [
        _hour("2026-11-13T19:00:00+00:00", "sunny"),
        _hour("2026-11-13T21:00:00+00:00", "rainy", precipitation_probability=60),
        _hour("2026-11-13T20:00:00+00:00", "cloudy")]}}
    held = HeldConnections()
    held.connect(HOME.id, "http://ha.test", "k", NAME)
    services.register(Connections, held)
    services.register(Homes, AnyHousehold(made))
    services.register(SettingsReader, Switches({"weather_entities": [ENTITY]}))
    services.register(Weather, RoutedWeather({NAME: HaWeather()}))
    services.register(People, FakePeople())
    services.register(Presence, FakePresence(frozenset()))
    yield made
    for interface in _SERVICES:
        services.unregister(interface)


def _read() -> Forecast:
    return asyncio.run(services.get(Weather).forecast(HOME.id))


def _glance() -> Glance:
    return asyncio.run(glance(HOME.id, lambda: NOW))


def _sky() -> GlanceWeather:
    sky = _glance().weather
    assert isinstance(sky, GlanceWeather)
    return sky


def test_the_picked_entity_is_read_now_and_hour_by_hour_on_the_households_clock(house: MemoryHouse) -> None:
    before = datetime.now(UTC)
    sky = _sky()
    assert (sky.temperature, sky.temperature_unit, sky.condition) == (7.4, "°C", "partly_cloudy")
    assert before <= sky.read_at <= datetime.now(UTC)
    assert sky.hours == (GlanceHour("13:00", 6.0, "cloudy", None), GlanceHour("14:00", 6.0, "rain", 60))
    assert house.done[0][2:] == ("weather.get_forecasts", (ENTITY,), {"type": "hourly"})


def test_with_nothing_picked_the_house_is_not_asked(house: MemoryHouse) -> None:
    services.register(SettingsReader, Switches({}))
    with pytest.raises(NotConnected):
        _read()
    assert house.reads == 0 and _glance().weather == "not_connected"


def test_a_switched_off_port_has_no_weather(house: MemoryHouse) -> None:
    off = Switches({"weather_entities": [ENTITY]})
    off.off = frozenset({"weather"})
    services.register(SettingsReader, off)
    assert _glance().weather == "not_connected"


def test_a_word_or_temperature_it_does_not_know_stays_unknown(house: MemoryHouse) -> None:
    house.things = [state(ENTITY, "Yard", "zq_drizzle", temperature=7.4, temperature_unit="K")]
    with pytest.raises(WeatherUnavailable):
        _read()
    house.things = [state(ENTITY, "Yard", "zq_drizzle", temperature=7.4, temperature_unit="°F")]
    found = _read()
    assert (found.temperature, found.unit, found.condition) == (7.4, "°F", None)


def test_an_entity_with_no_hourly_forecast_is_not_asked_for_one(house: MemoryHouse) -> None:
    house.things = [state(ENTITY, "Yard", "sunny", temperature=7, temperature_unit="°C", supported_features=1)]
    assert _read().hours == () and house.done == []


@pytest.mark.parametrize("break_it", ["down", "gone", "unavailable", "refused", "odd_response"])
def test_a_picked_entity_that_cannot_be_read_says_so(house: MemoryHouse, break_it: str) -> None:
    if break_it == "down":
        house.down = True
    elif break_it == "gone":
        house.things = []
    elif break_it == "unavailable":
        house.things = [state(ENTITY, "Yard", "unavailable")]
    elif break_it == "refused":
        house.refuse = "no"
    else:
        house.returns["weather.get_forecasts"] = {ENTITY: {"forecast": [{"datetime": "soon"}]}}
    with pytest.raises(WeatherUnavailable):
        _read()
    assert _glance().weather == "unknown"


class Hanging(Weather):
    async def forecast(self, household_id: int) -> Forecast:
        await asyncio.Event().wait()
        raise AssertionError("never")


def test_a_hanging_source_leaves_the_rest_of_the_glance(house: MemoryHouse, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(glance_module, "WEATHER_WAIT_S", 0.05)
    services.register(Weather, Hanging())
    seen = asyncio.run(asyncio.wait_for(glance(HOME.id, lambda: NOW), 2))
    assert seen.weather == "unknown" and seen.home == () and seen.locale == HOME.locale
