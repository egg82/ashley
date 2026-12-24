"""`GET /api/people/{id}/removal` and `GET /api/people/removed` through the real app over a real database: what is counted
as one person's alone, each count beside a row it leaves out, and who may ask."""

from collections.abc import Generator
from datetime import datetime, timedelta
from typing import Any

import pytest
from admin_role_support import Deployment, app_client, as_browser, deployment, session_for, set_admin
from ashley import services
from ashley.home_assistant.homes import Homes
from ashley.people.removal_reads import NullRemovalReads, RemovalReads
from automations_support import FakeHouse
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, scalar
from fastapi.testclient import TestClient
from install_support import AnyHousehold
from signin_support import FakeIdp


@pytest.fixture
def home(db_url: str) -> Deployment:
    found = deployment(db_url)
    set_admin(db_url, found.ana)
    return found


@pytest.fixture
def client(home: Deployment) -> Generator[TestClient]:
    for made in app_client(home.url, FakeIdp()):
        as_browser(made, session_for(home.url, home.ana))
        yield made


@pytest.fixture
def house(client: TestClient) -> FakeHouse:
    made = FakeHouse()
    services.register(Homes, AnyHousehold(made.house()))
    return made


def preview(client: TestClient, person: int) -> dict[str, Any]:
    got = client.get(f"/api/people/{person}/removal")
    assert got.status_code == 200, got.text
    body: dict[str, Any] = got.json()
    return body


def made(url: str, statement: str, args: tuple[object, ...]) -> int:
    return int(scalar(url, statement, args))


def chat(home: Deployment, owner: int, deleted: bool = False) -> None:
    made(home.url, "INSERT INTO chats (household_id, owner_id, title, deleted_at) VALUES (%s, %s, 'zqTitle', "
                   "CASE WHEN %s THEN now() END) RETURNING id", (home.first, owner, deleted))


def bench(home: Deployment, owner: int, listed: bool = True, closed: bool = False) -> int:
    return made(home.url, "INSERT INTO benches (household_id, owner_id, title, listed, closed_at, next_seq) "
                          "VALUES (%s, %s, 'zqTitle', %s, CASE WHEN %s THEN now() END, 9) RETURNING id",
                (home.first, owner, listed, closed))


def fact(home: Deployment, about: int | None, owner: int | None, visibility: str, current: bool = True) -> None:
    talk = made(home.url, "INSERT INTO conversations (household_id, kind) VALUES (%s, 'chat') RETURNING id", (home.first,))
    made(home.url, "INSERT INTO facts (household_id, about_id, owner_id, visibility, visibility_stated, kind, standing, "
                   "text, source_conversation_id, valid_from, valid_to) VALUES (%s, %s, %s, %s, false, 'preference', "
                   "false, 'zqText', %s, now(), CASE WHEN %s THEN NULL ELSE now() END) RETURNING id",
         (home.first, about, owner, visibility, talk, current))


def connection(home: Deployment, owner: int | None, kind: str = "google", label: str = "") -> int:
    return made(home.url, "INSERT INTO connections (household_id, kind, label, base_url, secret, added_by, person_id) "
                          "VALUES (%s, %s, %s, 'https://box.test', 'x', %s, %s) RETURNING id",
                (home.first, kind, label, home.ben, owner))


def reminder(home: Deployment, person: int, by: int, fired: bool = False) -> None:
    made(home.url, "INSERT INTO wakes (household_id, kind, event_id, event, at, due_at, person_id, made_by, brief, "
                   "settled_at, outcome, delivery, route) VALUES (%s, 'reminder', gen_random_uuid()::text, 'reminder', "
                   "now(), now(), %s, %s, 'zqText', CASE WHEN %s THEN now() END, CASE WHEN %s THEN 'turn' END, "
                   "CASE WHEN %s THEN 'sending' END, 'phone') RETURNING id", (home.first, person, by, fired, fired, fired))


def watch(home: Deployment, person: int, target: str, state: str) -> None:
    made(home.url, "INSERT INTO watches (household_id, person_id, kind, target, label, armed_by, track, when_clauses, "
                   "interval_s, expires_at, state, reason, ended_at) VALUES (%s, %s, 'claude_session', %s, 'zqText', "
                   "'ashley', ARRAY['seq'], '[]', 15, now() + interval '1 hour', %s, "
                   "CASE %s WHEN 'paused' THEN 'unreachable' WHEN 'ended' THEN 'expired' END, "
                   "CASE WHEN %s = 'ended' THEN now() END) RETURNING id",
         (home.first, person, target, state, state, state))


def installed(home: Deployment, on: int, seq: int, by: int | None, action: str = "install", ending: str = "done",
              shadow: bool = False, piece: int = 1) -> str:
    """A recorded install or uninstall on bench `on`, asked by `by`'s command; the automation's id."""
    automation = f"ashley_bench_{on}_piece_{piece}"
    made(home.url, "INSERT INTO bench_commands (bench_id, household_id, seq, person_id, command, outcome, effect) "
                   "VALUES (%s, %s, %s, %s, '{\"type\": \"add\"}', 'accepted', '{}') RETURNING seq",
         (on, home.first, seq, by))
    made(home.url, "INSERT INTO bench_installs (household_id, bench_id, seq, piece_id, action, automation_id, touched, "
                   "ending, finished_at, shadow) VALUES (%s, %s, %s, %s, %s, %s, true, %s, now(), %s) RETURNING seq",
         (home.first, on, seq, piece, action, automation, ending, shadow))
    return automation


NOTHING: dict[str, object] = {"private_chats": 0, "projects": 0, "own_facts": 0, "own_connections": 0, "own_reminders": 0,
           "own_watches": 0, "automations": [], "proton_mailbox": False, "keep_days": 30}


def test_someone_with_nothing_is_counted_as_nothing(home: Deployment, client: TestClient) -> None:
    assert preview(client, home.ben) == NOTHING


def test_chats_and_projects_of_theirs_are_counted(home: Deployment, client: TestClient) -> None:
    chat(home, home.ben)
    chat(home, home.ben, deleted=True)
    chat(home, home.cy)
    bench(home, home.ben)
    bench(home, home.ben, closed=True)
    bench(home, home.ben, listed=False)
    bench(home, home.cy)
    assert preview(client, home.ben) == NOTHING | {"private_chats": 1, "projects": 2}


@pytest.mark.parametrize(("about", "owner", "visibility", "counted"), [
    (None, "ben", "private", 1), ("cy", "ben", "discreet", 0), (None, "ben", "discreet", 1), ("ben", "ben", "discreet", 1),
    ("cy", "ben", "private", 1), (None, "ben", "shared", 0), ("cy", "ben", "shared", 0),
    ("ben", None, "shared", 1), ("ben", "ben", "shared", 1), ("ben", "cy", "discreet", 0), (None, "cy", "private", 0),
    (None, None, "members", 0)])
def test_a_fact_is_counted_when_the_erasure_would_take_it(
        home: Deployment, client: TestClient, about: str | None, owner: str | None, visibility: str, counted: int) -> None:
    who = {"ben": home.ben, "cy": home.cy}
    fact(home, None if about is None else who[about], None if owner is None else who[owner], visibility)
    assert preview(client, home.ben)["own_facts"] == counted


def test_a_fact_no_longer_held_is_not_counted(home: Deployment, client: TestClient) -> None:
    fact(home, home.ben, home.ben, "private", current=False)
    assert preview(client, home.ben)["own_facts"] == 0


def test_connections_reminders_and_watches_of_theirs_are_counted(home: Deployment, client: TestClient) -> None:
    connection(home, home.ben)
    connection(home, None, label="house")
    connection(home, home.cy, label="cy")
    reminder(home, home.ben, home.ben)
    reminder(home, home.ben, home.ana)
    reminder(home, home.ben, home.ben, fired=True)
    reminder(home, home.cy, home.ben)
    watch(home, home.ben, "a", "armed")
    watch(home, home.ben, "b", "paused")
    watch(home, home.ben, "c", "ended")
    watch(home, home.cy, "a", "armed")
    assert preview(client, home.ben) == NOTHING | {"own_connections": 1, "own_reminders": 1, "own_watches": 2}


@pytest.mark.parametrize(("state", "held"), [("connected", True), ("locked", True), ("signed_out", False)])
def test_a_proton_mailbox_is_said_until_its_account_is_signed_out(
        home: Deployment, client: TestClient, state: str, held: bool) -> None:
    theirs = connection(home, home.ben, "proton")
    made(home.url, "INSERT INTO proton_bridge_accounts (household_id, connection_id, proton_user_id, state, addresses, "
                   "synced_epoch) VALUES (%s, %s, 'u', %s, ARRAY['a@box.test'], 0) RETURNING id",
         (home.first, theirs, state))
    assert preview(client, home.ben)["proton_mailbox"] is held
    assert preview(client, home.cy)["proton_mailbox"] is False


def test_the_automations_they_installed_are_named_as_the_house_names_them(
        home: Deployment, client: TestClient, house: FakeHouse) -> None:
    project, others = bench(home, home.ben), bench(home, home.cy)
    kept = installed(home, project, 1, home.ben)
    press = installed(home, project, 2, None, piece=2)
    elsewhere = installed(home, others, 1, home.ben)
    gone = installed(home, project, 3, home.ben, piece=3)
    installed(home, project, 4, home.ben, action="uninstall", piece=3)
    theirs = installed(home, others, 2, home.cy, piece=2)
    trial = installed(home, project, 5, home.ben, shadow=True, piece=4)
    refused = installed(home, project, 6, home.ben, ending="refused", piece=5)
    for automation in (kept, press, elsewhere, theirs, trial, refused):
        house.add(automation, f"Name of {automation}")
    assert gone not in house.configs
    assert preview(client, home.ben)["automations"] == [
        {"automation_id": a, "name": f"Name of {a}"} for a in sorted((kept, press, elsewhere))]


def test_one_the_house_still_has_after_an_undo_is_named(
        home: Deployment, client: TestClient, house: FakeHouse) -> None:
    project = bench(home, home.ben)
    kept = installed(home, project, 1, home.ben)
    installed(home, project, 2, home.ben)
    installed(home, project, 3, home.ben, action="uninstall")
    house.add(kept, "Porch light")
    assert preview(client, home.ben)["automations"] == [{"automation_id": kept, "name": "Porch light"}]


def test_a_house_that_cannot_be_asked_leaves_only_the_automations_unsaid(
        home: Deployment, client: TestClient, house: FakeHouse) -> None:
    house.down_after = 0
    assert preview(client, home.ben) == NOTHING
    installed(home, bench(home, home.ben), 1, home.ben)
    assert preview(client, home.ben) == NOTHING | {"projects": 1, "automations": None}


@pytest.mark.parametrize("path", ["/api/people/{ben}/removal", "/api/people/removed"])
def test_what_cannot_be_read_is_unavailable_never_empty(home: Deployment, client: TestClient, path: str) -> None:
    services.register(RemovalReads, NullRemovalReads())
    got = client.get(path.format(ben=home.ben))
    assert (got.status_code, got.json()["code"]) == (503, "unavailable")


@pytest.mark.parametrize("path", ["/api/people/{ben}/removal", "/api/people/removed"])
def test_only_an_admin_reads_either(home: Deployment, client: TestClient, path: str) -> None:
    as_browser(client, session_for(home.url, home.cy))
    got = client.get(path.format(ben=home.ben))
    assert (got.status_code, got.json()["code"]) == (403, "admin_only")


def test_a_person_the_household_does_not_have_now_is_404(home: Deployment, client: TestClient) -> None:
    scalar(home.url, "UPDATE people SET removed_at = now() WHERE id = %s RETURNING id", (home.cy,))
    for person in (home.kim, home.cy, 987654):
        got = client.get(f"/api/people/{person}/removal")
        assert (got.status_code, got.json()["code"]) == (404, "not_found"), person


def gone(home: Deployment, person: int, ago: str, by: int | None, erased: bool = False) -> None:
    scalar(home.url, "UPDATE people SET removed_at = now() - %s::interval, removed_by = %s, "
                     "erased_at = CASE WHEN %s THEN now() END WHERE id = %s RETURNING id", (ago, by, erased, person))


def test_the_removed_are_listed_latest_first_with_how_long_they_can_be_put_back(
        home: Deployment, client: TestClient) -> None:
    gone(home, home.ben, "31 days", None)
    gone(home, home.cy, "1 day", home.ana)
    gone(home, home.kim, "1 day", None)
    got = client.get("/api/people/removed")
    assert got.status_code == 200, got.text
    first, second = got.json()["removed_people"]
    assert (first["id"], first["name"], first["removed_by"], first["expired"]) == (
        home.cy, "Cy", {"id": home.ana, "name": "Ana"}, False)
    assert (second["id"], second["removed_by"], second["expired"]) == (home.ben, None, True)
    for entry in (first, second):
        kept = datetime.fromisoformat(entry["restorable_until"]) - datetime.fromisoformat(entry["removed_at"])
        assert kept == timedelta(days=30)


def test_someone_erased_is_not_listed(home: Deployment, client: TestClient) -> None:
    gone(home, home.ben, "40 days", home.ana, erased=True)
    assert client.get("/api/people/removed").json() == {"removed_people": []}
