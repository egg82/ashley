"""Home Assistant's adapters registered behind the neutral ports it serves (`ashley.wiring` calls `register`)."""

from collections.abc import Callable, Coroutine
from typing import Any

from .. import services
from ..calendars import wired
from ..todos.routed import RoutedTodos
from ..todos.todos import Todos
from ..weather.routed import RoutedWeather
from ..weather.weather import Weather
from . import calendars, todos, weather


def register() -> Callable[[], Coroutine[Any, Any, None]]:
    """Returns the closer of the calendars' HTTP client."""
    services.register(Todos, RoutedTodos({todos.NAME: todos.HaTodos()}))
    services.register(Weather, RoutedWeather({weather.NAME: weather.HaWeather()}))
    return wired.register({calendars.NAME: calendars.HaCalendars()})
