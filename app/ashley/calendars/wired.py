"""The Calendars port and the Google calendar listing composed (`ashley.home_assistant.adapters.register` calls
`register`, giving the adapters that name their own calendars)."""

from collections.abc import Callable, Coroutine, Mapping
from typing import Any

import httpx2

from .. import services
from ..connections.listers import ResourceListers
from . import google_config
from .calendars import Calendars
from .google_calendars import NAME as GOOGLE, GoogleCalendars
from .google_wire import GoogleWire
from .routed import RoutedCalendars
from .source import CalendarSource


def register(adapters: Mapping[str, CalendarSource]) -> Callable[[], Coroutine[Any, Any, None]]:
    """Returns the closer of the HTTP client."""
    http = httpx2.AsyncClient(follow_redirects=False)
    config = google_config.load()
    google = GoogleCalendars(GoogleWire(http, config), config)
    services.register(Calendars, RoutedCalendars(adapters, listed={GOOGLE: google}))
    services.register(ResourceListers, ResourceListers({GOOGLE: {"calendar": google.listing}}))
    return http.aclose
