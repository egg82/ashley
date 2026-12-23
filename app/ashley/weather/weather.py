"""The Weather service (`ashley.services`): the household's weather as neutral records (`model`), from the one
connection that serves the `weather` port. It only reads. Callers import this module and `model`; adapters implement
`source.WeatherSource`."""

from abc import abstractmethod

from ..services import Service
from .model import Forecast, NotConnected


class Weather(Service):
    @classmethod
    def null(cls) -> "Weather":
        return NullWeather()

    @abstractmethod
    async def forecast(self, household_id: int) -> Forecast:
        """The weather now and in the hours ahead. Raises NotConnected, WeatherUnavailable. Logs `weather.read` with the
        hour count and duration_ms, or `weather.unread` with the reason."""


class NullWeather(Weather):
    """No household has a weather source."""

    async def forecast(self, household_id: int) -> Forecast:
        raise NotConnected
