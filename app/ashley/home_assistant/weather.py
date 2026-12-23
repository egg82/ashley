"""Home Assistant's weather behind the Weather port: the `weather` entity the household picked in its `weather_entities`
setting, its state and attributes, and its hourly `weather.get_forecasts` when it has one. Only here are its field names
read, as https://www.home-assistant.io/integrations/weather/ gives them."""

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from .. import services
from ..connections.model import Opened
from ..weather.model import Condition, Forecast, Hour, Unit, WeatherFailed
from ..weather.source import WeatherSource
from . import house_values
from .ha_json import JsonObject, is_list, obj, rows
from .homes import Homes, HomesUnavailable
from .house import HouseRejected, HouseUnavailable, State

NAME = "home_assistant"
ACTION = "weather.get_forecasts"
HOURLY = 2
"""`WeatherEntityFeature.FORECAST_HOURLY` in an entity's `supported_features`."""

_CONDITIONS: Mapping[str, Condition] = {
    "clear-night": "clear", "sunny": "clear", "partlycloudy": "partly_cloudy", "cloudy": "cloudy", "fog": "fog",
    "windy": "windy", "windy-variant": "windy", "rainy": "rain", "pouring": "heavy_rain",
    "lightning-rainy": "thunderstorm", "lightning": "lightning", "snowy-rainy": "sleet", "snowy": "snow",
    "hail": "hail", "exceptional": "exceptional"}


class HaWeather(WeatherSource):
    async def forecast(self, opened: Opened) -> Forecast | None:
        household_id = opened.connection.household_id
        picked = (await house_values.read(household_id)).weather_entities
        if not picked:
            return None
        try:
            home = await services.get(Homes).of(household_id)
            if home is None:
                return None
            state = next((s for s in await home.house.states() if s.id == picked[0] and s.domain == "weather"), None)
            if state is None or state.state == "unavailable":
                raise WeatherFailed("unreachable")
            hours: list[Hour] | None = []
            if _features(state.attributes.get("supported_features")) & HOURLY:
                done = await home.house.perform(ACTION, (state.id,), {"type": "hourly"})
                hours = parse_hours(done.response, state.id)
        except HouseRejected as e:
            raise WeatherFailed("refused") from e
        except (HomesUnavailable, HouseUnavailable) as e:
            raise WeatherFailed("unreachable") from e
        forecast = None if hours is None else _forecast(state, tuple(hours))
        if forecast is None:
            raise WeatherFailed("unrecognised")
        return forecast


def _forecast(state: State, hours: tuple[Hour, ...]) -> Forecast | None:
    """None when the state says neither a condition nor a temperature with its unit."""
    unit = _unit(state.attributes.get("temperature_unit"))
    temperature = None if unit is None else _float(state.attributes.get("temperature"))
    condition = _CONDITIONS.get(state.state)
    if temperature is None and condition is None:
        return None
    return Forecast(temperature, None if temperature is None else unit, condition, hours, datetime.now(UTC))


def parse_hours(response: Mapping[str, Any] | None, entity: str) -> list[Hour] | None:
    """The hours of `entity` in a `weather.get_forecasts` response; None when it is not that shape."""
    held = obj((response or {}).get(entity)).get("forecast")
    if not is_list(held):
        return None
    out: list[Hour] = []
    for row in rows(held):
        hour = _hour(row)
        if hour is None:
            return None
        out.append(hour)
    return out


def _hour(row: JsonObject) -> Hour | None:
    value = row.get("datetime")
    if not isinstance(value, str):
        return None
    try:
        at = datetime.fromisoformat(value)
    except ValueError:
        return None
    if at.tzinfo is None:
        return None
    chance = _float(row.get("precipitation_probability"))
    condition = row.get("condition")
    return Hour(at, _float(row.get("temperature")), _CONDITIONS.get(condition) if isinstance(condition, str) else None,
                None if chance is None else round(chance))


def _unit(value: object) -> Unit | None:
    return "°C" if value == "°C" else "°F" if value == "°F" else None


def _float(value: object) -> float | None:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None


def _features(value: object) -> int:
    return value if isinstance(value, int) else 0
