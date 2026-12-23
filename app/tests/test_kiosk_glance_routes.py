"""`GET /api/kiosk/glance` under a paired device: who of the household is home by name, the calendar once a source
answers, and unknown said as unknown."""

from datetime import datetime

from ashley import services
from ashley.api.kiosk_glance_models import KioskGlance
from ashley.senses.calendar import Calendar, CalendarEvent, CalendarRead
from fastapi.testclient import TestClient
from respond_support import ALANA, Fakes, wired as wired
from test_kiosk_routes import client as client, devices as devices, live as live


def test_the_glance_names_only_the_household_people_home(client: TestClient, wired: Fakes) -> None:
    wired.presence.answer = frozenset({ALANA.id, 99})
    body = client.get("/api/kiosk/glance").json()
    assert KioskGlance.model_validate(body) == KioskGlance(home=["Alana"], not_connected=["calendar", "reminders"],
                                                           locale="en-US", clock="24h", calendar=None, weather=None,
                                                           weather_connected=False, shared_list=None,
                                                           shared_list_state="not_connected")
    assert set(body) == {"home", "not_connected", "locale", "clock", "calendar", "weather", "weather_connected",
                         "shared_list", "shared_list_state"}


def test_the_glance_carries_the_calendar_once_a_source_answers(client: TestClient, wired: Fakes) -> None:
    class Today(Calendar):
        async def events(self, household_id: int, start: datetime, end: datetime) -> CalendarRead:
            return (CalendarEvent("Soccer", start.replace(hour=16, minute=30)),)

    services.register(Calendar, Today())
    try:
        body = KioskGlance.model_validate(client.get("/api/kiosk/glance").json())
    finally:
        services.unregister(Calendar)
    assert body.not_connected == ["reminders"]
    assert body.calendar is not None and [(e.title, e.day, e.time) for e in body.calendar] == [("Soccer", "today", "16:30")]


def test_the_glance_says_unknown_when_presence_cannot_tell(client: TestClient, wired: Fakes) -> None:
    wired.presence.answer = None
    assert KioskGlance.model_validate(client.get("/api/kiosk/glance").json()).home is None
