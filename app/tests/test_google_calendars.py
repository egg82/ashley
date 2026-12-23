"""Google's calendars as the Calendars port reads them (`ashley.calendars.google_calendars`), over a fake Google whose
bodies are shaped as its reference gives them
(https://developers.google.com/workspace/calendar/api/v3/reference/calendarList/list and .../events/list): what is listed,
what an event reads as, a calendar Google no longer has, one calendar reached by two connections, and a connection
granted before the calendar scope. Nothing logged names a title, an address or a calendar id."""

import asyncio
import logging
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta, timezone
from typing import Any

import httpx2
import pytest
from ashley import services
from ashley.calendars import google_config
from ashley.calendars.calendars import Calendars
from ashley.calendars.google_calendars import GoogleCalendars
from ashley.calendars.google_wire import GoogleWire
from ashley.calendars.model import Agenda, NotConnected
from ashley.calendars.routed import RoutedCalendars
from ashley.connections.connections import Connections
from ashley.connections.kinds import ConnectionKinds, OAuth, ResourcesUnavailable
from ashley.connections.listers import ResourceListers
from ashley.connections.model import Connection, Listed, Opened, Resource, ResourceKind
from ashley.connections.renewal import Renewal
from ashley.connections.resource_sync import sync
from ashley.connections.resources import ConnectionResources, NullConnectionResources, Usable, Use, permits
from ashley.connections.settings_read import NullSettingsReader, SettingsReader
from ashley.google.kind import GOOGLE
from ashley.home_assistant.connected_homes import ConnectedHomes
from ashley.home_assistant.kind import HOME_ASSISTANT
from money_support import HeldConnections

ZONE = timezone(timedelta(hours=1))
START, END = datetime(2026, 11, 13, tzinfo=ZONE), datetime(2026, 11, 20, tzinfo=ZONE)
NOW = datetime(2026, 11, 13, tzinfo=UTC)
SCOPE = "https://www.googleapis.com/auth/calendar.readonly"
ME, THEM, MINE, THEIRS = 1, 2, 41, 42
TEAM = "team#holiday@group.calendar.google.test"
SECRET_TITLE = "Zq dentist"


def login(connection: int, person: int | None, scopes: tuple[str, ...] = (SCOPE,)) -> Opened:
    return Opened(Connection(connection, 1, "google", "https://www.googleapis.com", person, NOW, NOW,
                             person_id=person, scopes=scopes), "refresh")


def event(title: str | None, start: str, end: str, **more: Any) -> dict[str, Any]:
    field = "dateTime" if "T" in start else "date"
    named = {} if title is None else {"summary": title}
    return {"kind": "calendar#event", "status": "confirmed", "start": {field: start}, "end": {field: end},
            **named, **more}


class Google:
    """`events` and `entries` are pages; `status` answers a calendar id with that status instead."""

    def __init__(self) -> None:
        self.entries: list[list[dict[str, Any]]] = [[]]
        self.events: dict[str, list[list[dict[str, Any]]]] = {}
        self.status: dict[str, int] = {}
        self.asked: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.asked.append(request)
        path = request.url.raw_path.decode().split("?")[0].removeprefix("/calendar/v3/")
        if path == "users/me/calendarList":
            pages, name = self.entries, "list"
        else:
            name = httpx2.URL("http://x/" + path).path.split("/")[2]
            pages = self.events.get(name, [[]])
        if name in self.status:
            return httpx2.Response(self.status[name], json={"error": {"code": self.status[name]}})
        at = int(request.url.params.get("pageToken", "0"))
        more = {"nextPageToken": str(at + 1)} if at + 1 < len(pages) else {}
        return httpx2.Response(200, json={"items": pages[at], **more})


class Tokens(Renewal):
    async def access_token(self, connection_id: int, household_id: int, person_id: int | None = None) -> str | None:
        return "access"


class Logins(HeldConnections):
    def __init__(self, *held: Opened) -> None:
        super().__init__()
        self.logins = {o.connection.id: o for o in held}

    async def opened(self, connection_id: int, household_id: int, person_id: int | None = None) -> Opened | None:
        one = self.logins.get(connection_id)
        return one if one is not None and one.connection.person_id == person_id else None


class Gate(NullConnectionResources):
    """The real rule (`permits`) over the resources given by connection, and what `listed` wrote."""

    def __init__(self, *held: tuple[Opened, Resource]) -> None:
        self.held = held
        self.wrote: list[tuple[ResourceKind, list[str]]] = []

    async def usable(self, use: Use, changing: bool, kind: ResourceKind = "mailbox") -> tuple[Usable, ...]:
        return tuple(Usable(o.connection, r) for o, r in self.held
                     if r.kind == kind and permits(use, changing, o.connection, r, True))

    async def listed(self, connection_id: int, household_id: int, found: Sequence[Listed],
                     kind: ResourceKind = "mailbox") -> tuple[Resource, ...]:
        self.wrote.append((kind, [f.ref for f in found]))
        return ()


def calendar(ref: str, shared: bool = False) -> Resource:
    return Resource(ref, "calendar", ref, shared)


@pytest.fixture
def google() -> Iterator[Google]:
    fake = Google()
    services.register(ConnectionKinds, ConnectionKinds((GOOGLE,)))
    services.register(Renewal, Tokens())
    services.register(Connections, Logins(login(MINE, ME), login(THEIRS, THEM)))
    yield fake


def adapter(fake: Google, **changes: int) -> GoogleCalendars:
    config = replace(google_config.load(), **changes)
    http = httpx2.AsyncClient(transport=httpx2.MockTransport(fake))
    return GoogleCalendars(GoogleWire(http, config), config)


def agenda(fake: Google, gate: Gate, use: Use = Use(1, ME, True), only: tuple[str, ...] | None = None) -> Agenda:
    services.register(ConnectionResources, gate)
    services.register(Calendars, RoutedCalendars({}, {"google": adapter(fake)}))
    return asyncio.run(services.get(Calendars).agenda(use, START, END, only))


def listing(fake: Google, opened: Opened, **changes: int) -> tuple[Listed, ...]:
    return asyncio.run(adapter(fake, **changes).listing(opened))


def test_the_listing_follows_pages_and_leaves_out_what_cannot_be_read_or_stored(google: Google) -> None:
    google.entries = [
        [{"id": "me@example.test", "summary": "me@example.test", "accessRole": "owner", "primary": True},
         {"id": "busy@example.test", "summary": "Busy only", "accessRole": "freeBusyReader"}],
        [{"id": TEAM, "summary": "Holidays", "summaryOverride": "Bank holidays", "accessRole": "reader"},
         {"id": "x" * 201, "summary": "Too long to store", "accessRole": "reader"}]]
    assert listing(google, login(MINE, ME)) == (Listed("me@example.test", "calendar", "me@example.test"),
                                                Listed(TEAM, "calendar", "Bank holidays"))
    assert [r.url.params.get("pageToken") for r in google.asked] == [None, "1"]
    assert google.asked[0].headers["authorization"] == "Bearer access"


@pytest.mark.parametrize("status", [401, 403, 429, 500])
def test_a_listing_google_refuses_keeps_what_is_stored(google: Google, status: int) -> None:
    google.status["list"] = status
    with pytest.raises(ResourcesUnavailable):
        listing(google, login(MINE, ME))


def test_a_listing_longer_than_the_bound_is_not_stored_in_part(google: Google) -> None:
    google.entries = [[{"id": "a", "summary": "A", "accessRole": "owner"}], [{"id": "b", "summary": "B", "accessRole": "owner"}]]
    with pytest.raises(ResourcesUnavailable):
        listing(google, login(MINE, ME), list_pages=1)


def test_events_are_read_as_the_reference_shapes_them(google: Google) -> None:
    google.events[TEAM] = [[
        event("Already running", "2026-11-12T23:00:00+01:00", "2026-11-13T02:00:00+01:00"),
        event(SECRET_TITLE, "2026-11-13T09:00:00+01:00", "2026-11-13T10:00:00+01:00", location="Zq street 1"),
        event("Cancelled", "2026-11-13T11:00:00+01:00", "2026-11-13T12:00:00+01:00", status="cancelled"),
        event("Declined", "2026-11-13T13:00:00+01:00", "2026-11-13T14:00:00+01:00",
              attendees=[{"self": True, "responseStatus": "declined"}])],
        [event("Someone else declined", "2026-11-14T13:00:00+01:00", "2026-11-14T14:00:00+01:00",
               attendees=[{"responseStatus": "declined"}, {"self": True, "responseStatus": "accepted"}]),
         event(None, "2026-11-15", "2026-11-16"),
         event("All day before", "2026-11-12", "2026-11-14")]]
    found = agenda(google, Gate((login(MINE, ME), calendar(TEAM))))
    running, first, second, third, before = found.events
    assert (running.title, before.title, before.start) == ("Already running", "All day before", date(2026, 11, 12))
    assert (first.title, first.start, first.all_day, first.location, first.calendar_id) == (
        SECRET_TITLE, datetime(2026, 11, 13, 9, tzinfo=ZONE), False, "Zq street 1", TEAM)
    assert second.title == "Someone else declined"
    assert (third.title, third.start, third.end, third.all_day) == (None, date(2026, 11, 15), date(2026, 11, 16), True)
    asked = google.asked[0].url
    assert "team%23holiday%40group.calendar.google.test/events" in asked.raw_path.decode()
    assert dict(asked.params) == {"timeMin": START.isoformat(), "timeMax": END.isoformat(), "singleEvents": "true",
                                  "orderBy": "startTime", "maxResults": "250"}


def test_an_event_is_in_the_window_it_overlaps_and_one_with_no_end_by_its_start(google: Google) -> None:
    google.events[TEAM] = [[
        event("Ended as it began", "2026-11-12T23:00:00+01:00", "2026-11-13T00:00:00+01:00"),
        event("Ends just inside", "2026-11-12T23:00:00+01:00", "2026-11-13T00:01:00+01:00"),
        event("All day, last day before", "2026-11-12", "2026-11-13"),
        event("All day, last day first", "2026-11-12", "2026-11-14"),
        event("No end, began before", "2026-11-12T23:00:00+01:00", "2026-11-13T02:00:00+01:00", endTimeUnspecified=True),
        event("No end, begins with it", "2026-11-13T00:00:00+01:00", "2026-11-13T00:00:00+01:00", endTimeUnspecified=True),
        event("Starts as it ends", "2026-11-20T00:00:00+01:00", "2026-11-20T01:00:00+01:00")]]
    found = agenda(google, Gate((login(MINE, ME), calendar(TEAM))))
    assert [e.title for e in found.events] == ["Ends just inside", "All day, last day first", "No end, begins with it"]


def test_a_calendar_google_no_longer_has_is_left_out_and_the_rest_are_read(google: Google) -> None:
    google.status["gone"] = 404
    google.events["here"] = [[event("Here", "2026-11-14", "2026-11-15")]]
    found = agenda(google, Gate((login(MINE, ME), calendar("gone")), (login(MINE, ME), calendar("here"))))
    assert [c.id for c in found.calendars] == ["here"] and [e.title for e in found.events] == ["Here"]
    assert found.unread == ()


@pytest.mark.parametrize(("gone", "failed"), [(404, 404), (404, 500), (200, 500), (200, 429), (200, 403)])
def test_a_connection_that_cannot_be_read_is_unread(google: Google, gone: int, failed: int) -> None:
    if gone != 200:
        google.status["one"] = gone
    google.status["two"] = failed
    found = agenda(google, Gate((login(MINE, ME), calendar("one")), (login(MINE, ME), calendar("two"))))
    assert found == Agenda((), (), ("google",))


def read_through(google: Google) -> list[tuple[str, str]]:
    return [(r.url.path.split("/")[4], r.headers["authorization"]) for r in google.asked]


@pytest.mark.parametrize("shared_on", [MINE, THEIRS])
def test_a_calendar_two_connections_reach_is_read_once_where_it_is_shared(google: Google, shared_on: int) -> None:
    google.events["fam"] = [[event("Dinner", "2026-11-14", "2026-11-15")]]
    gate = Gate((login(MINE, ME), calendar("fam", shared_on == MINE)),
                (login(THEIRS, THEM), calendar("fam", shared_on == THEIRS)))
    found = agenda(google, gate, Use(1, THEM if shared_on == MINE else ME, True))
    assert [(c.connection_id, c.visibility) for c in found.calendars] == [(shared_on, "shared")]
    assert len(found.events) == 1 and len(google.asked) == 1
    owners = agenda(google, gate, Use(1, THEM if shared_on == THEIRS else ME, True))
    assert [c.connection_id for c in owners.calendars] == [shared_on]


def test_the_owner_reads_a_calendar_both_keep_through_their_own(google: Google) -> None:
    gate = Gate((login(MINE, ME), calendar("fam")), (login(THEIRS, THEM), calendar("fam")))
    found = agenda(google, gate, Use(1, THEM, True))
    assert [(c.connection_id, c.visibility) for c in found.calendars] == [(THEIRS, "private")]


def test_a_shared_copy_wins_over_the_owners_own_kept_one(google: Google) -> None:
    gate = Gate((login(MINE, ME), calendar("fam")), (login(THEIRS, THEM), calendar("fam", True)))
    assert [(c.connection_id, c.visibility) for c in agenda(google, gate).calendars] == [(THEIRS, "shared")]


def test_a_grant_from_before_calendars_is_not_asked_and_its_mail_is_still_listed(google: Google) -> None:
    async def mailbox(opened: Opened) -> tuple[Listed, ...]:
        return (Listed("me@example.test", "mailbox", "me@example.test"),)

    old = login(MINE, ME, ("https://www.googleapis.com/auth/gmail.modify",))
    gate = Gate()
    services.register(ConnectionResources, gate)
    services.register(ConnectionKinds, ConnectionKinds((replace(GOOGLE, resources=mailbox),)))
    services.register(ResourceListers, ResourceListers({"google": {"calendar": adapter(google).listing}}))
    try:
        asyncio.run(sync(old))
    finally:
        services.unregister(ResourceListers)
    assert gate.wrote == [("mailbox", ["me@example.test"]), ("calendar", [])] and google.asked == []
    with pytest.raises(NotConnected):
        agenda(google, gate)


def test_no_line_logged_names_a_title_an_address_or_a_calendar(
        google: Google, caplog: pytest.LogCaptureFixture) -> None:
    google.events[TEAM] = [[event(SECRET_TITLE, "2026-11-14", "2026-11-15", location="Zq street 1")]]
    google.status["gone@example.test"] = 404
    with caplog.at_level(logging.INFO):
        agenda(google, Gate((login(MINE, ME), calendar(TEAM)), (login(MINE, ME), calendar("gone@example.test"))))
        google.status[TEAM] = 500
        agenda(google, Gate((login(MINE, ME), calendar(TEAM))))
    hers = [r for r in caplog.records if r.name.startswith("ashley")]   # `ashley.logs` drops the client's own lines
    logged = [(r.msg, r.__dict__.get("fields")) for r in hers]
    assert {"calendar.gone", "calendar.unread", "calendar.read"} <= {msg for msg, _ in logged}
    text = repr(logged) + " ".join(r.getMessage() for r in hers)
    assert not [s for s in ("Zq", "team", "gone@", "example") if s in text]


class Off(NullSettingsReader):
    async def ports_off(self, household_id: int) -> Mapping[int, frozenset[str]]:
        return {1: frozenset({"calendar"})}


def test_a_households_google_calendars_do_not_stand_in_for_its_house_calendars_switched_off() -> None:
    held = HeldConnections()
    held.connect(1, kind=HOME_ASSISTANT.name)
    held.connect(1, kind="google")
    services.register(ConnectionKinds, ConnectionKinds((HOME_ASSISTANT, GOOGLE)))
    services.register(SettingsReader, Off())
    assert not asyncio.run(ConnectedHomes(held).reads_calendars(1))
    services.register(SettingsReader, NullSettingsReader())
    assert asyncio.run(ConnectedHomes(held).reads_calendars(1))


def test_an_account_connected_before_calendars_is_asked_to_allow_them() -> None:
    assert isinstance(GOOGLE.connect, OAuth)
    old = ("openid", "https://www.googleapis.com/auth/userinfo.email", "https://www.googleapis.com/auth/gmail.modify")
    assert GOOGLE.connect.missing(old) == [SCOPE] and "calendar" in GOOGLE.ports
