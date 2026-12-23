"""The weather as the household's screens show it, whichever service holds it: plain records whose fields are stated in
weather terms. An adapter (for Home Assistant, `ashley.home_assistant.weather`) fills them from its service's own
shapes; nothing outside it knows those shapes."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

Condition = Literal["clear", "partly_cloudy", "cloudy", "fog", "windy", "rain", "heavy_rain", "thunderstorm",
                    "lightning", "sleet", "snow", "hail", "exceptional"]
"""What the sky is doing. A source's word with no place here is None, never the nearest one."""

Unit = Literal["°C", "°F"]

Reason = Literal["refused", "unreachable", "unrecognised"]
"""Why a read failed, as `ashley.calendars.model.Reason` has it."""


@dataclass(frozen=True)
class Hour:
    """The forecast for the hour starting at `at`, aware. `rain_chance` is a percentage, None when the source gives
    none."""

    at: datetime
    temperature: float | None
    condition: Condition | None
    rain_chance: int | None


@dataclass(frozen=True)
class Forecast:
    """What one source said at `read_at`: the temperature and condition then, in `unit` (None with no temperature), and
    the `hours` ahead as the source lists them, empty when it gives none."""

    temperature: float | None
    unit: Unit | None
    condition: Condition | None
    hours: tuple[Hour, ...]
    read_at: datetime


class WeatherFailed(Exception):
    def __init__(self, reason: Reason) -> None:
        super().__init__(reason)
        self.reason: Reason = reason


class WeatherUnavailable(Exception):
    """A weather source is picked and cannot be read now."""


class NotConnected(Exception):
    """The household has picked no weather source, or switched it off."""
