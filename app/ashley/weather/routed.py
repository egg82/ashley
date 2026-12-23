"""The Weather port wired: the first connection serving `weather` (`ashley.connections.ports.opened`, which honours the
household's switches) is read by the adapter of its kind."""

import logging
import time
from collections.abc import Mapping

from .. import logs, services
from ..connections import ports
from ..connections.connections import Connections, ConnectionsUnavailable
from .model import Forecast, NotConnected, WeatherFailed, WeatherUnavailable
from .source import WeatherSource
from .weather import Weather

log = logging.getLogger("ashley.weather")


class RoutedWeather(Weather):
    def __init__(self, adapters: Mapping[str, WeatherSource]) -> None:
        self._adapters = dict(adapters)

    async def forecast(self, household_id: int) -> Forecast:
        began = time.monotonic()
        try:
            opened = await ports.opened(services.get(Connections), "weather", household_id)
        except ConnectionsUnavailable as e:
            raise WeatherUnavailable from e
        if opened is None or (adapter := self._adapters.get(opened.connection.kind)) is None:
            raise NotConnected
        try:
            found = await adapter.forecast(opened)
        except WeatherFailed as e:
            logs.warning(log, "weather.unread", source=opened.connection.kind, connection=opened.connection.id,
                         reason=e.reason)
            raise WeatherUnavailable from e
        if found is None:
            raise NotConnected
        logs.info(log, "weather.read", source=opened.connection.kind, hours=len(found.hours),
                  duration_ms=int((time.monotonic() - began) * 1000))
        return found
