"""Who may read a calendar its owner keeps, through every caller of the Calendars port: its owner where the reply reaches
them alone, and nobody else, for `connected`, `agenda` and her tool; a shared one on every turn. One refused is as if it
were not there: its service is not asked and nothing names it. A watch armed with tools reads the shared ones alone, on
its wake's turn and on its checks."""

import asyncio
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, date, datetime

import pytest
from ashley import services
from ashley.calendars.calendars import Calendars
from ashley.calendars.model import Agenda, Calendar, CalendarsFailed, Event, NotConnected
from ashley.calendars.routed import RoutedCalendars
from ashley.calendars.source import EventSource
from ashley.channels.audience import calendar_use_of
from ashley.channels.model import Inbound
from ashley.channels.watch_reads import ChannelToolReads
from ashley.connections.connections import Connections
from ashley.connections.kinds import ConnectionKinds
from ashley.connections.model import Connection, Opened, Resource, ResourceKind
from ashley.connections.resources import ConnectionResources, NullConnectionResources, Usable, Use, permits
from ashley.google.kind import GOOGLE
from ashley.people.people import People
from ashley.tools.calendar_specs import EVENTS
from ashley.watches.tool_reads import Text
from money_support import HeldConnections
from respond_support import HOME, FakePeople

NOW = datetime(2026, 11, 13, 20, 0, tzinfo=UTC)
OWNER, OTHER, CONNECTION = 1, 2, 41
GOOGLES = Connection(CONNECTION, HOME.id, "google", "https://www.googleapis.com", OWNER, NOW, NOW, person_id=OWNER)
KEPT, SHARED = Resource("zq-kept", "calendar", "Mine", False), Resource("zq-shared", "calendar", "Ours", True)
ALONE = Inbound(household_id=HOME.id, thread="web:1", text="what is on?", kind="chat", medium="text", audience="owner",
                speaker_id=OWNER, shared=False, place=None, channel="web")


class Gate(NullConnectionResources):
    """The real rule (`permits`) over the resources given."""

    def __init__(self, *held: Resource) -> None:
        self.held = held

    async def usable(self, use: Use, changing: bool, kind: ResourceKind = "mailbox") -> tuple[Usable, ...]:
        return tuple(Usable(GOOGLES, r) for r in self.held if r.kind == kind and permits(use, changing, GOOGLES, r, True))


class Logins(HeldConnections):
    async def opened(self, connection_id: int, household_id: int, person_id: int | None = None) -> Opened | None:
        return Opened(GOOGLES, "t") if (connection_id, person_id) == (CONNECTION, OWNER) else None


class Titles(EventSource):
    def __init__(self) -> None:
        self.asked: list[str] = []
        self.down = False

    async def events(self, opened: Opened, calendars: tuple[Calendar, ...], start: datetime,
                     end: datetime) -> tuple[Event, ...]:
        self.asked += [c.id for c in calendars]
        if self.down:
            raise CalendarsFailed("unreachable")
        return tuple(Event(f"in {c.id}", date(2026, 11, 13), None, True, None, c.id) for c in calendars)


@pytest.fixture
def source() -> Iterator[Titles]:
    made = Titles()
    services.register(ConnectionKinds, ConnectionKinds((replace(GOOGLE, ports=frozenset({"mail", "calendar"})),)))
    services.register(Connections, Logins())
    services.register(ConnectionResources, Gate(KEPT, SHARED))
    services.register(People, FakePeople())
    services.register(Calendars, RoutedCalendars({}, {"google": made}))
    yield made


def agenda(use: Use) -> Agenda:
    return asyncio.run(services.get(Calendars).agenda(use, NOW, NOW))


def connected(use: Use) -> bool:
    return asyncio.run(services.get(Calendars).connected(use))


REFUSED = {
    "the owner on a shared speaker": replace(ALONE, audience="present", shared=True, channel="voice", medium="spoken"),
    "the owner with a screen showing it": replace(ALONE, device_id=7),
    "another member alone": replace(ALONE, speaker_id=OTHER),
    "a speaker nobody named": replace(ALONE, speaker_id=None, heard_as=OWNER, audience="present", shared=True),
    "a wake armed with tools": replace(ALONE, unprompted=True, tools_only=("todo_change",)),
    "a wake with every tool": replace(ALONE, unprompted=True)}


@pytest.mark.parametrize("inbound", [ALONE, replace(ALONE, unprompted=True, reads_only=True)])
def test_the_owner_alone_reads_what_they_keep_beside_what_they_share(source: Titles, inbound: Inbound) -> None:
    got = agenda(calendar_use_of(inbound))
    assert [(c.id, c.visibility) for c in got.calendars] == [(KEPT.ref, "private"), (SHARED.ref, "shared")]
    assert [e.calendar_id for e in got.events] == [KEPT.ref, SHARED.ref] and got.unread == ()


@pytest.mark.parametrize("who", REFUSED)
def test_every_other_turn_reads_the_shared_one_and_never_asks_for_the_kept(source: Titles, who: str) -> None:
    got = agenda(calendar_use_of(REFUSED[who]))
    assert [c.id for c in got.calendars] == [SHARED.ref] and source.asked == [SHARED.ref]


@pytest.mark.parametrize("who", REFUSED)
def test_a_connection_whose_calendars_are_all_kept_is_as_if_not_connected(source: Titles, who: str) -> None:
    services.register(ConnectionResources, Gate(KEPT))
    source.down = True
    use = calendar_use_of(REFUSED[who])
    assert not connected(use) and connected(calendar_use_of(ALONE))
    with pytest.raises(NotConnected):
        agenda(use)
    assert source.asked == []


def test_a_source_that_fails_is_unread_for_who_may_read_it(source: Titles) -> None:
    source.down = True
    assert agenda(calendar_use_of(ALONE)) == Agenda((), (), ("google",))


@pytest.mark.parametrize("acts", [False, True])
def test_a_watchs_check_reads_the_kept_calendar_only_when_its_wake_can_do_nothing_but_read(
        source: Titles, acts: bool) -> None:
    got = asyncio.run(ChannelToolReads().read(HOME.id, OWNER, EVENTS, {}, acts))
    assert isinstance(got, Text)
    assert ("zq-kept" in got.text) is not acts and "zq-shared" in got.text
