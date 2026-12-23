"""The Calendars service (`ashley.services`): a household's calendars and their events as neutral records (`model`),
from every connection that serves the `calendar` port and that the household has not switched off, labelled with its
source. A calendar its owner keeps is read only for them alone; a caller that cannot say who hears passes a `Use` with no
speaker, which reads the shared ones. It only reads. Callers import this module and `model`; adapters implement `source.CalendarSource`."""

from abc import abstractmethod
from datetime import datetime

from ..connections.resources import Use
from ..services import Service
from .model import Agenda, NotConnected


class Calendars(Service):
    @classmethod
    def null(cls) -> "Calendars":
        return NullCalendars()

    @abstractmethod
    async def connected(self, use: Use) -> bool:
        """Whether a turn of `use` may read a calendar of any of the household's connections now. Raises CalendarsUnavailable."""

    @abstractmethod
    async def agenda(self, use: Use, start: datetime, end: datetime,
                     only: tuple[str, ...] | None = None) -> Agenda:
        """The calendars a turn of `use` may read, of every serving connection (those whose id is in `only` when given), and their events that
        overlap [`start`, `end`), both aware (`ashley.calendars.source.EventSource.events`). A source that fails is named in `Agenda.unread`, not raised;
        one the turn may read nothing of is not asked, and is as if it were not connected. Raises
        NotConnected, CalendarsUnavailable. Logs `calendar.read` with counts and duration_ms, never a title."""


class NullCalendars(Calendars):
    """No household has a calendar source."""

    async def connected(self, use: Use) -> bool:
        return False

    async def agenda(self, use: Use, start: datetime, end: datetime,
                     only: tuple[str, ...] | None = None) -> Agenda:
        raise NotConnected
