"""A person's house routes: the household's lights and scenes listed and pressed from a signed-in screen, and the house at
a glance. A press is carried out by the same tool a kiosk's is, so the tool's own refusals apply; it is the person's act and
counts against their rate."""

from dataclasses import replace

import pytest
from ashley import logs
from ashley.api.house_models import HouseGlance
from ashley.api.models import KioskControls
from ashley.channels.kiosk.controls import ACTIONS
from ashley.home_assistant import irreversible
from ashley.senses.presence import Place
from ashley.printing.model import NotConnected, PrintingFailed, PrintingUnavailable
from ashley.tools.house_act import Rules
from house_routes_support import OTHER, OTHER_HOME, World, printer, work_item, world as world
from kiosk_support import HOME, Kiosk, kiosk as kiosk
from web_chat_support import error_of


def listed(world: World, person: int = 1) -> dict[str, str | None]:
    got = world.get("/api/house/controls", person)
    assert got.status_code == 200
    return {c.name: c.label for c in KioskControls.model_validate(got.json()).controls}


# ---- GET /api/house/controls ----------------------------------------------------------------------------------------

def test_only_lights_and_scenes_are_listed_each_with_a_stable_name(world: World) -> None:
    assert listed(world) == {"light-zq-hall": "Hall", "light-zq-porch-lamp": "Porch", "scene-zq-night": "Night"}


def test_every_listed_control_is_an_action_the_kiosk_may_run(world: World) -> None:
    from ashley.channels.kiosk.house_controls import of_entities
    found = of_entities(world.catalogues[HOME])
    assert found and all(c.action in ACTIONS for c in found)
    assert {c.action for c in found} == {"light.toggle", "scene.turn_on"}


def test_a_light_shows_whether_it_is_on_and_a_scene_or_an_unknown_light_shows_null(world: World) -> None:
    world.homes.houses[HOME].things = [t for t in world.homes.houses[HOME].things if t.id != "light.zq_porch_lamp"]
    world.homes.houses[HOME].things[0] = replace(world.homes.houses[HOME].things[0], state="on")
    got = KioskControls.model_validate(world.get("/api/house/controls").json())
    assert {c.name: c.on for c in got.controls} == {"light-zq-hall": True, "light-zq-porch-lamp": None, "scene-zq-night": None}


def test_a_house_that_cannot_be_read_still_lists_the_controls_with_no_state(world: World) -> None:
    world.homes.down = True
    got = KioskControls.model_validate(world.get("/api/house/controls").json())
    assert len(got.controls) == 3 and all(c.on is None for c in got.controls)


def test_an_entity_whose_name_does_not_fit_or_clashes_is_left_out() -> None:
    from ashley.channels.kiosk.house_controls import of_entities
    from ashley.connections.model import CatalogueEntity as E
    got = of_entities([E("light.a_b", "One", "light", None), E("light.a.b", "Two", "light", None), E("light.ok", " ", "light", None),
                       E("light." + "x" * 40, "Long", "light", None), E("switch.a", "S", "switch", None)])
    assert [(c.id, c.label) for c in got] == [("light-ok", "light.ok")]


def test_each_household_lists_its_own(world: World) -> None:
    assert listed(world, OTHER.id) == {"light-zq-hall": "Their hall", "light-zq-other": "Other"}


# ---- POST /api/house/controls/{name} --------------------------------------------------------------------------------

def test_a_press_runs_the_tool_the_kiosk_runs_on_the_named_entity(world: World) -> None:
    got = world.post("/api/house/controls/light-zq-hall")
    assert got.status_code == 200 and got.json() == {"done": True}
    assert [(a, ids) for _, _, a, ids, _ in world.homes.houses[HOME].done] == [("light.toggle", ("light.zq_hall",))]
    assert world.everyday.asked == [HOME]


def test_a_scene_is_pressed_with_its_own_action(world: World) -> None:
    assert world.post("/api/house/controls/scene-zq-night").json() == {"done": True}
    assert [(a, ids) for _, _, a, ids, _ in world.homes.houses[HOME].done] == [("scene.turn_on", ("scene.zq_night",))]


def test_a_press_the_tool_judges_irreversible_is_refused_and_does_nothing(world: World) -> None:
    world.everyday.rules = Rules((), (), irreversible.parse({"operations": ["perform:light.toggle"]}))
    got = world.post("/api/house/controls/light-zq-hall")
    assert got.status_code == 200 and got.json() == {"done": False}
    assert world.homes.houses[HOME].done == []


@pytest.mark.parametrize("name", ["switch-zq-oven", "lock-zq-front", "light-nowhere", "light-zq-other", "scene-zq-hall"])
def test_a_name_that_is_not_a_light_or_scene_of_the_household_is_404_and_does_nothing(world: World, name: str) -> None:
    got = world.post(f"/api/house/controls/{name}")
    assert got.status_code == 404 and error_of(got).code == "not_found"
    assert world.homes.houses[HOME].done == [] and world.kiosk.sessions.counted == []


@pytest.mark.parametrize("name", ["Light-zq-hall", "light.zq_hall", "x" * 41])
def test_a_name_outside_the_alphabet_is_422(world: World, name: str) -> None:
    assert world.post(f"/api/house/controls/{name}").status_code == 422
    assert world.homes.houses[HOME].done == []


def test_a_body_cannot_change_what_is_pressed(world: World) -> None:
    world.post("/api/house/controls/light-zq-hall", body={"action": "lock.unlock", "ids": ["lock.zq_front"]})
    assert [(a, ids) for _, _, a, ids, _ in world.homes.houses[HOME].done] == [("light.toggle", ("light.zq_hall",))]


def test_a_person_of_another_household_cannot_press_this_ones_name_and_presses_their_own(world: World) -> None:
    assert world.post("/api/house/controls/light-zq-porch-lamp", OTHER.id).status_code == 404
    assert world.homes.houses[HOME].done == [] and world.homes.houses[OTHER_HOME].done == []
    assert world.post("/api/house/controls/light-zq-hall", OTHER.id).json() == {"done": True}
    assert world.homes.houses[HOME].done == [] and len(world.homes.houses[OTHER_HOME].done) == 1


def test_the_press_names_the_person_in_the_log_and_is_not_an_outside_action(world: World,
                                                                         capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()
    capsys.readouterr()
    assert world.post("/api/house/controls/light-zq-hall", 2).json() == {"done": True}   # NeverRecorded fails a record
    seen = capsys.readouterr()
    line = next(l for l in (seen.out + seen.err).splitlines() if "event=kiosk.control" in l)
    assert "person=2" in line and "control=light-zq-hall" in line and "outcome=ok" in line and "device=" not in line


def test_the_kiosk_press_still_names_its_device(kiosk: Kiosk, capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()
    capsys.readouterr()
    kiosk.post("/api/kiosk/controls/hall-light")
    seen = capsys.readouterr()
    line = next(l for l in (seen.out + seen.err).splitlines() if "event=kiosk.control" in l)
    assert "device=9" in line and "person=" not in line


# ---- auth, site and rate --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("method,path", [("GET", "/api/house/controls"), ("POST", "/api/house/controls/light-zq-hall"),
                                         ("GET", "/api/house/glance")])
def test_no_session_or_a_stale_one_is_401(world: World, method: str, path: str) -> None:
    from web_chat_support import JSON
    for cookie in ({}, {"cookie": "__Host-ashley_session=t-999"}, {"cookie": "__Host-ashley_kiosk=zqTOKEN-kiosk-5521"}):
        got = world.kiosk.app.request(method, path, headers={**JSON, **cookie}, json={} if method == "POST" else None)
        assert got.status_code == 401 and error_of(got).code == "unauthorized"
    assert world.homes.houses[HOME].done == [] and world.kiosk.sessions.counted == []


def test_a_press_from_another_site_or_not_json_is_403_and_does_nothing(world: World) -> None:
    path = "/api/house/controls/light-zq-hall"
    got = world.post(path, headers={"origin": "https://evil.test"})
    assert got.status_code == 403 and error_of(got).code == "forbidden"
    plain = world.kiosk.app.post(path, content=b"x", headers={"content-type": "text/plain", "origin": "https://ashley.test",
                                                              "cookie": "__Host-ashley_session=t-1"})
    assert plain.status_code == 403
    assert world.homes.houses[HOME].done == [] and world.kiosk.sessions.counted == []


def test_each_press_counts_against_the_person_and_reads_never_do(world: World) -> None:
    for path in ("/api/house/controls", "/api/house/glance"):
        world.get(path)
    assert world.kiosk.sessions.counted == []
    world.post("/api/house/controls/light-zq-hall", 1)
    world.post("/api/house/controls/scene-zq-night", 2)
    assert world.kiosk.sessions.counted == [1, 2]


def test_over_the_rate_is_429_and_does_nothing(world: World) -> None:
    world.kiosk.sessions.over = True
    got = world.post("/api/house/controls/light-zq-hall")
    assert got.status_code == 429 and error_of(got).code == "rate_limited"
    assert world.homes.houses[HOME].done == []
    assert world.get("/api/house/controls").status_code == 200


def test_sessions_down_is_503_on_a_press_and_does_nothing(world: World) -> None:
    world.kiosk.sessions.down = True
    assert world.post("/api/house/controls/light-zq-hall").status_code == 503
    assert world.homes.houses[HOME].done == []


def test_a_catalogue_that_cannot_be_read_is_503(world: World) -> None:
    from ashley.connections.connections import ConnectionsUnavailable

    async def down(household_id: int, person_id: int) -> list[object]:
        raise ConnectionsUnavailable("down")
    world.patch.setattr("ashley.channels.kiosk.house_controls.entities", down)
    assert world.get("/api/house/controls").status_code == 503
    assert world.post("/api/house/controls/light-zq-hall").status_code == 503
    assert world.homes.houses[HOME].done == [] and world.kiosk.sessions.counted == []


# ---- GET /api/house/glance ------------------------------------------------------------------------------------------

def glance(world: World) -> HouseGlance:
    got = world.get("/api/house/glance")
    assert got.status_code == 200
    return HouseGlance.model_validate(got.json())


def test_the_glance_names_who_is_home_as_the_kiosk_does(world: World) -> None:
    world.kiosk.presence.at_home = frozenset({12, 1})
    assert glance(world).home == ["Alana", "Twelve"]
    world.kiosk.presence.at_home = None
    assert glance(world).home is None


def test_the_glance_says_where_each_away_person_is_by_the_zone_name_alone(world: World) -> None:
    world.kiosk.presence.at_home = frozenset({1})
    world.kiosk.presence.elsewhere = {2: Place("zone", "School"), 12: Place("away")}
    got = world.get("/api/house/glance").json()
    assert got["away"] == [{"name": "Ella", "place": "School"}, {"name": "Twelve", "place": None}]
    assert got["home"] == ["Alana"]


def test_the_glance_has_no_away_list_when_presence_cannot_tell(world: World) -> None:
    world.kiosk.presence.at_home = None
    assert world.get("/api/house/glance").json()["away"] is None


def test_needs_attention_counts_what_waits_on_the_person_the_printers_that_fault_and_a_readable_house(world: World) -> None:
    world.waiting = [work_item("waiting_on_you"), work_item("running"), work_item("waiting_on_you")]
    world.printing.error = None
    world.printing.rows = (printer("a", "hms"), printer("b"), printer("c", "x", "y"))
    assert glance(world).needs_attention.model_dump() == {"waiting_on_you": 2, "printer_faults": 2, "house_unreadable": False, "fixes": []}


def test_nothing_waiting_and_no_faults_is_zero_not_unknown(world: World) -> None:
    world.printing.error = None
    world.printing.rows = (printer("a"),)
    assert glance(world).needs_attention.model_dump() == {"waiting_on_you": 0, "printer_faults": 0, "house_unreadable": False, "fixes": []}


def test_what_cannot_be_read_is_unknown_never_zero_or_false(world: World) -> None:
    from ashley.errands.errands import ErrandsUnavailable
    world.waiting = ErrandsUnavailable("down")
    world.homes.houses.pop(HOME)
    got = glance(world).needs_attention
    assert got.model_dump() == {"waiting_on_you": None, "printer_faults": None, "house_unreadable": None, "fixes": None}


@pytest.mark.parametrize("error", [PrintingFailed("unreachable"), PrintingUnavailable("down"), NotConnected()])
def test_printers_that_cannot_be_read_are_unknown(world: World, error: Exception) -> None:
    world.printing.error = error
    assert glance(world).needs_attention.printer_faults is None


def test_more_printers_than_were_read_is_unknown(world: World) -> None:
    world.printing.error = None
    world.printing.rows = (printer("a", "x"),)
    world.printing.total = 80
    assert glance(world).needs_attention.printer_faults is None


def test_a_house_that_does_not_answer_is_unreadable_and_one_that_is_down_in_the_registry_is_too(world: World) -> None:
    world.homes.houses[HOME].down = True
    assert glance(world).needs_attention.house_unreadable is True
    world.homes.houses[HOME].down = False
    world.homes.down = True
    assert glance(world).needs_attention.house_unreadable is True


def test_the_glance_carries_nothing_but_what_the_model_names(world: World) -> None:
    assert set(world.get("/api/house/glance").json()) == set(HouseGlance.model_fields)


# ---- the glance's calendar ------------------------------------------------------------------------------------------

def test_the_glance_carries_the_calendar_as_the_kiosk_does(world: World) -> None:
    from datetime import UTC, datetime
    from ashley import services
    from ashley.senses.calendar import Calendar, CalendarEvent, CalendarRead

    class Today(Calendar):
        async def events(self, household_id: int, start: datetime, end: datetime) -> CalendarRead:
            return (CalendarEvent("Dentist", datetime.now(UTC).astimezone(start.tzinfo).replace(hour=9, minute=30)),)

    seen = glance(world)
    assert seen.calendar is None and seen.calendar_connected is False
    services.register(Calendar, Today())
    try:
        seen = glance(world)
    finally:
        services.unregister(Calendar)
    assert seen.calendar_connected is True
    assert [(e.title, e.day, e.time) for e in seen.calendar or []] == [("Dentist", "today", "09:30")]


# ---- an attention row's fix -----------------------------------------------------------------------------------------

FIX = "/api/house/attention/fix"


def with_fixables(world: World) -> None:
    from house_double_support import state
    world.homes.houses[HOME].things += [
        state("lock.zq_front", "Front door", "unlocked"), state("lock.zq_back", "Back door", "locked"),
        state("cover.zq_garage", "Garage", "open", device_class="garage"), state("cover.zq_blind", "Blind", "open", device_class="blind"),
        state("cover.zq_gate", "Gate", "closed", device_class="gate")]


def acts(world: World) -> list[tuple[str, tuple[str, ...]]]:
    return [(a, ids) for _, _, a, ids, _ in world.homes.houses[HOME].done]


def test_an_unlocked_lock_and_an_open_door_cover_come_with_the_one_safe_action_that_clears_them(world: World) -> None:
    with_fixables(world)
    got = world.get("/api/house/glance").json()["needs_attention"]["fixes"]
    assert got == [{"entity_id": "cover.zq_garage", "name": "Garage", "problem": "open", "action": "cover.close_cover"},
                   {"entity_id": "lock.zq_front", "name": "Front door", "problem": "unlocked", "action": "lock.lock"}]


def test_fixes_are_unknown_not_none_when_the_house_cannot_be_read(world: World) -> None:
    world.homes.down = True
    got = world.get("/api/house/glance").json()["needs_attention"]
    assert got["house_unreadable"] is True and got["fixes"] is None


def test_a_tap_on_a_fix_runs_it_as_the_persons_own_press(world: World) -> None:
    with_fixables(world)
    got = world.post(FIX, 2, body={"entity_id": "lock.zq_front", "action": "lock.lock"})
    assert got.status_code == 200 and got.json() == {"done": True}
    assert acts(world) == [("lock.lock", ("lock.zq_front",))]
    assert world.kiosk.sessions.counted == [2]


@pytest.mark.parametrize("action", ["lock.unlock", "lock.open", "cover.open_cover", "cover.toggle", "light.turn_on", "light.turn_off",
                                    "homeassistant.restart", "lock.lock ", ""])
def test_unlock_and_open_and_anything_else_are_refused_whatever_the_client_sends_and_nothing_is_done(world: World,
                                                                                                    action: str) -> None:
    with_fixables(world)
    assert world.post(FIX, body={"entity_id": "lock.zq_back", "action": "lock.lock"}).status_code == 200   # the route is there
    before = acts(world)
    got = world.post(FIX, body={"entity_id": "lock.zq_front", "action": action})
    assert got.status_code == 422 and acts(world) == before


def test_a_fix_names_a_thing_of_the_actions_own_domain_in_this_household(world: World) -> None:
    with_fixables(world)
    for body, person in (({"entity_id": "light.zq_hall", "action": "lock.lock"}, 1),
                         ({"entity_id": "lock.zq_front", "action": "cover.close_cover"}, 1),
                         ({"entity_id": "lock.zq_front", "action": "lock.lock"}, OTHER.id)):
        got = world.post(FIX, person, body=body)
        assert got.status_code == 404 and error_of(got).code == "not_found"
    assert acts(world) == []


def test_a_fix_needs_a_session_the_same_site_and_the_persons_rate(world: World) -> None:
    from web_chat_support import JSON
    with_fixables(world)
    body = {"entity_id": "lock.zq_front", "action": "lock.lock"}
    got = world.kiosk.app.post(FIX, json=body, headers=JSON)
    assert got.status_code == 401 and error_of(got).code == "unauthorized"
    assert world.post(FIX, headers={"origin": "https://evil.test"}, body=body).status_code == 403
    world.kiosk.sessions.over = True
    got = world.post(FIX, body=body)
    assert got.status_code == 429 and error_of(got).code == "rate_limited"
    assert acts(world) == []


def test_a_fix_on_a_house_that_cannot_be_read_is_503_and_does_nothing(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    with_fixables(world)
    body = {"entity_id": "lock.zq_front", "action": "lock.lock"}
    logs.setup()
    capsys.readouterr()
    assert world.post(FIX, 2, body=body).status_code == 200
    seen = capsys.readouterr()
    line = next(l for l in (seen.out + seen.err).splitlines() if "event=house.fix" in l)
    assert "person=2" in line and "action=lock.lock" in line and "outcome=ok" in line and "zq_front" not in line
    world.homes.down = True
    assert world.post(FIX, body=body).status_code == 503
    assert len(acts(world)) == 1
