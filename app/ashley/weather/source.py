"""One service's weather, behind the Weather port: the adapter contract. An adapter reads only; the router
(`ashley.weather.routed`) chooses which connection is asked."""

from abc import ABC, abstractmethod

from ..connections.model import Opened
from .model import Forecast


class WeatherSource(ABC):
    @abstractmethod
    async def forecast(self, opened: Opened) -> Forecast | None:
        """The weather the connection gives now; None when nobody has picked what it should read. Raises
        WeatherFailed."""
