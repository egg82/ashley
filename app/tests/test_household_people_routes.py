"""Smoke tests for the household's people routes: `POST /api/people`, `GET /api/signins/waiting`, `POST
/api/signins/waiting/{id}/map` and `PUT /api/signins/waiting/{id}/dismissed`. Each does its one job for an admin and
is refused for a member; the permission behaviour in depth is the blind suite's."""

import hashlib

import psycopg
import pytest
from admin_role_support import ORIGIN, Deployment, app_client, as_browser, deployment, session_for, set_admin
from ashley.signin.identity import sub_prefix
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, run, scalar
from fastapi.testclient import TestClient
from signin_support import FakeIdp
from test_signin_postgres import sessions


@pytest.fixture
def home(db_url: str) -> Deployment:
    found = deployment(db_url)
    set_admin(db_url, found.ana)
    return found


def refuse(url: str, sub: str, username: str = "kestrel") -> str:
    scalar(url, "INSERT INTO signin_unmapped (system, external_id, username) VALUES ('oidc', %s, %s) RETURNING 1",
           (sub, username))
    return sub_prefix(sub)


def as_person(client: TestClient, url: str, person: int) -> None:
    as_browser(client, session_for(url, person))


def people_of(url: str, household: int) -> list[str]:
    with psycopg.connect(url) as conn:
        return [r[0] for r in conn.execute("SELECT name FROM people WHERE household_id = %s ORDER BY id",
                                           (household,)).fetchall()]


def test_post_people_adds_a_person_for_an_admin_and_is_refused_for_a_member(home: Deployment) -> None:
    for client in app_client(home.url, FakeIdp()):
        as_person(client, home.url, home.ben)
        refused = client.post("/api/people", json={"name": "Dee"}, headers=ORIGIN)
        assert (refused.status_code, refused.json()["code"]) == (403, "admin_only")
        as_person(client, home.url, home.ana)
        got = client.post("/api/people", json={"name": "  Dee "}, headers=ORIGIN)
        assert (got.status_code, got.json()["name"], got.json()["admin"]) == (201, "Dee", False)
        assert client.post("/api/people", json={"name": "   "}, headers=ORIGIN).status_code == 422
    assert people_of(home.url, home.first) == ["Ana", "Ben", "Cy", "Dee"]


def test_get_waiting_lists_a_refused_sign_in_by_its_hash_for_an_admin_only(home: Deployment) -> None:
    waiting = refuse(home.url, "sub-kestrel")
    dismissed = refuse(home.url, "sub-ghost", "ghost")
    scalar(home.url, "UPDATE signin_unmapped SET dismissed_at = now() WHERE external_id = 'sub-ghost' RETURNING 1")
    for client in app_client(home.url, FakeIdp()):
        as_person(client, home.url, home.ben)
        member = client.get("/api/signins/waiting")
        assert (member.status_code, member.json()["code"]) == (403, "admin_only") and "kestrel" not in member.text
        as_person(client, home.url, home.ana)
        listed = client.get("/api/signins/waiting").json()["signins"]
        assert [(w["signin_id"], w["username"], w["dismissed"]) for w in listed] == [(waiting, "kestrel", False)]
        assert "sub-kestrel" not in client.get("/api/signins/waiting").text
        both = client.get("/api/signins/waiting", params={"include_dismissed": "true"}).json()["signins"]
        assert {(w["signin_id"], w["dismissed"]) for w in both} == {(waiting, False), (dismissed, True)}


def test_map_lets_a_waiting_sign_in_in_as_an_existing_or_a_new_person(home: Deployment) -> None:
    first, second = refuse(home.url, "sub-first"), refuse(home.url, "sub-second", "second")
    for client in app_client(home.url, FakeIdp()):
        as_person(client, home.url, home.ben)
        denied = client.post(f"/api/signins/waiting/{first}/map", json={"person_id": home.cy}, headers=ORIGIN)
        assert (denied.status_code, denied.json()["code"]) == (403, "admin_only")
        as_person(client, home.url, home.ana)
        stranger = client.post(f"/api/signins/waiting/{first}/map", json={"person_id": home.kim}, headers=ORIGIN)
        assert (stranger.status_code, stranger.json()["code"]) == (404, "not_found")
        mapped = client.post(f"/api/signins/waiting/{first}/map", json={"person_id": home.cy}, headers=ORIGIN)
        assert (mapped.status_code, mapped.json()["id"]) == (200, home.cy)
        fresh = client.post(f"/api/signins/waiting/{second}/map", json={"name": "Dee"}, headers=ORIGIN)
        assert (fresh.status_code, fresh.json()["name"]) == (200, "Dee")
        assert client.post(f"/api/signins/waiting/{first}/map", json={"person_id": home.cy},
                           headers=ORIGIN).status_code == 404
        assert client.post(f"/api/signins/waiting/{second}/map", json={}, headers=ORIGIN).status_code == 422
        assert client.get("/api/signins/waiting").json() == {"signins": []}
    with psycopg.connect(home.url) as conn:
        owners = dict(conn.execute("SELECT a.external_id, p.name FROM accounts a JOIN people p ON p.id = a.person_id "
                                   "WHERE a.external_id IN ('sub-first', 'sub-second')").fetchall())
    assert owners == {"sub-first": "Cy", "sub-second": "Dee"}


def test_dismissing_hides_a_sign_in_even_after_it_tries_again_and_an_admin_can_bring_it_back(home: Deployment) -> None:
    waiting = refuse(home.url, "sub-kestrel")
    for client in app_client(home.url, FakeIdp()):
        as_person(client, home.url, home.ben)
        denied = client.put(f"/api/signins/waiting/{waiting}/dismissed", json={"dismissed": True}, headers=ORIGIN)
        assert (denied.status_code, denied.json()["code"]) == (403, "admin_only")
        as_person(client, home.url, home.ana)
        assert client.put(f"/api/signins/waiting/{waiting}/dismissed", json={"dismissed": True},
                          headers=ORIGIN).status_code == 204

        refuse(home.url, "sub-old", "old")
        scalar(home.url, "UPDATE signin_unmapped SET last_seen_at = now() - interval '400 days' RETURNING 1")

        async def tries_again() -> None:
            async with sessions(home.url) as s:
                await s.refused("oidc", "sub-kestrel", "kestrel")

        run(tries_again())
        assert scalar(home.url, "SELECT count(*) FROM signin_unmapped") == 1, "the undismissed old row is swept"
        assert client.get("/api/signins/waiting").json() == {"signins": []}
        assert client.put(f"/api/signins/waiting/{waiting}/dismissed", json={"dismissed": False},
                          headers=ORIGIN).status_code == 204
        assert [w["signin_id"] for w in client.get("/api/signins/waiting").json()["signins"]] == [waiting]
        gone = client.put("/api/signins/waiting/000000000000/dismissed", json={"dismissed": True}, headers=ORIGIN)
        assert gone.status_code == 404


def test_the_id_is_the_hash_prefix_the_refusal_logs() -> None:
    assert sub_prefix("sub-kestrel") == hashlib.sha256(b"sub-kestrel").hexdigest()[:12]
