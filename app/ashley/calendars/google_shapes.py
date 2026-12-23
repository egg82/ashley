"""The parts of Google Calendar's v3 answers that are read, as Google's reference names them
(https://developers.google.com/workspace/calendar/api/v3/reference/calendarList and .../events). Every other field is
ignored."""

from pydantic import BaseModel


class CalendarEntry(BaseModel):
    id: str
    summary: str | None = None
    summaryOverride: str | None = None
    accessRole: str


class CalendarList(BaseModel):
    items: list[CalendarEntry] = []
    nextPageToken: str | None = None


class Moment(BaseModel):
    """`date` for an all-day event, else `dateTime`."""

    date: str | None = None
    dateTime: str | None = None


class Attendee(BaseModel):
    self: bool = False
    responseStatus: str | None = None


class EventShape(BaseModel):
    status: str | None = None
    summary: str | None = None
    location: str | None = None
    start: Moment | None = None
    end: Moment | None = None
    endTimeUnspecified: bool = False
    attendees: list[Attendee] = []


class EventList(BaseModel):
    items: list[EventShape] = []
    nextPageToken: str | None = None
