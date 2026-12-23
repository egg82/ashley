"""`DELETE /api/people/{id}` and `POST /api/people/{id}/restore` through the real app over a real database: an admin only,
their own household only, never themselves; the person is signed out, their streams end, and putting them back returns them."""

from collections.abc import Generator

import pytest
from admin_role_support import ORIGIN, Deployment, app_client, as_browser, deployment, session_for, set_admin
from ashley import services
from ashley.live.events import PersonRemoved, Shown
from ashley.live.live import Live
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, scalar
from fastapi.testclient import TestClient
from live_support import FakeLive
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


def remove(client: TestClient, person: int) -> tuple[int, str]:
    got = client.delete(f"/api/people/{person}", headers=ORIGIN)
    return got.status_code, got.json()["code"] if got.content else ""


def restore(client: TestClient, person: int) -> tuple[int, dict[str, object]]:
    got = client.post(f"/api/people/{person}/restore", headers=ORIGIN)
    body: dict[str, object] = got.json()
    return got.status_code, body


def test_a_removal_signs_them_out_ends_their_streams_and_is_undone_by_a_restore(home: Deployment, client: TestClient) -> None:
    live = FakeLive()
    services.register(Live, live)
    theirs, mine = session_for(home.url, home.ben), session_for(home.url, home.ana)
    assert remove(client, home.ben) == (204, "")
    assert live.published == [PersonRemoved(Shown(home.first, home.ben))]
    assert [p["id"] for p in client.get("/api/people").json()["people"]] == [home.ana, home.cy]
    as_browser(client, theirs)
    assert client.get("/api/me").status_code == 401
    as_browser(client, mine)
    status, body = restore(client, home.ben)
    assert (status, body["id"], body["admin"]) == (200, home.ben, False)
    as_browser(client, theirs)
    assert client.get("/api/me").status_code == 401, "putting them back does not sign them in"


def test_refusals_change_nothing(home: Deployment, client: TestClient) -> None:
    assert remove(client, home.ana) == (409, "yourself")
    assert remove(client, home.kim) == (404, "not_found")
    assert restore(client, home.kim)[0] == 404
    as_browser(client, session_for(home.url, home.ben))
    assert remove(client, home.cy) == (403, "admin_only")
    assert restore(client, home.cy)[1]["code"] == "admin_only"
    assert scalar(home.url, "SELECT count(removed_at) FROM people") == 0


def test_too_late_to_put_back_is_expired(home: Deployment, client: TestClient) -> None:
    scalar(home.url, "UPDATE people SET removed_at = now() - interval '31 days' WHERE id = %s RETURNING id", (home.ben,))
    status, body = restore(client, home.ben)
    assert (status, body["code"]) == (409, "expired")
