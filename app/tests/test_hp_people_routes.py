"""Household people's routes, written blind from the contract (`openapi.json`, the route docstrings, `admin_gate`,
`Unmapped` and `decisions/people.md`): everything is an admin's, the list names a refused sign-in by its hash prefix and
never serves the sub, a map lets the account in as the person it names, a dismissal keeps it off the list across retries,
and an admin adds a person. Each refusal is a pair: the allowed request first, then the refused one with nothing changed."""

import pytest
from hp_support import (World, all_people, db_url as db_url, has_account, migrated_template as migrated_template,
                        people_of, post_json, put_json, signin_id, sub_hash, world as world)
from fastapi.testclient import TestClient
from httpx2 import Response

STRANGER = "zq-sub-stranger-0001"
OTHER = "zq-sub-stranger-0002"


def _add(client: TestClient, sid: str) -> Response:
    return post_json(client, "/api/people", {"name": "Dee"})


def _list(client: TestClient, sid: str) -> Response:
    return client.get("/api/signins/waiting")


def _map(client: TestClient, sid: str) -> Response:
    return post_json(client, f"/api/signins/waiting/{sid}/map", {"name": "Eve"})


def _dismiss(client: TestClient, sid: str) -> Response:
    return put_json(client, f"/api/signins/waiting/{sid}/dismissed", {"dismissed": True})


ROUTES = {"add": _add, "list": _list, "map": _map, "dismiss": _dismiss}


@pytest.mark.parametrize("route", sorted(ROUTES))
def test_a_member_is_refused_admin_only_and_nothing_changes(world: World, db_url: str, route: str) -> None:
    allowed, refused = world.stranger(STRANGER, "zqAllowed"), world.stranger(OTHER, "zqRefusedName")
    before = people_of(db_url, world.home.first)
    assert ROUTES[route](world.as_admin(), allowed).status_code in (200, 201, 204)

    got = ROUTES[route](world.as_member(), refused)
    assert got.status_code == 403
    assert got.json()["code"] == "admin_only"
    for secret in ("zqRefusedName", "zqAllowed", refused, allowed, sub_hash(OTHER), OTHER):
        assert secret not in got.text
    still = world.waiting(include_dismissed=True)
    assert refused in still and not still[refused]["dismissed"]
    assert not has_account(db_url, OTHER)
    after = people_of(db_url, world.home.first)
    assert len(after) == len(before) + (1 if route in ("add", "map") else 0)


@pytest.mark.parametrize("route", sorted(ROUTES))
def test_no_session_is_401_everywhere(world: World, route: str) -> None:
    sid = world.stranger(STRANGER)
    assert ROUTES[route](world.as_admin(), sid).status_code in (200, 201, 204)
    world.client.cookies.clear()
    got = ROUTES[route](world.client, signin_id(OTHER))
    assert got.status_code == 401
    assert got.json()["code"] == "unauthorized"


@pytest.mark.parametrize("headers", [{"origin": "https://evil.test"}, {"sec-fetch-site": "cross-site"}])
@pytest.mark.parametrize("route", ["add", "map", "dismiss"])
def test_a_write_from_another_site_is_forbidden_and_changes_nothing(world: World, db_url: str, route: str,
                                                                     headers: dict[str, str]) -> None:
    sid, other = world.stranger(STRANGER), world.stranger(OTHER)
    bodies = {"add": ("post", "/api/people", {"name": "Dee"}),
              "map": ("post", f"/api/signins/waiting/{sid}/map", {"name": "Eve"}),
              "dismiss": ("put", f"/api/signins/waiting/{sid}/dismissed", {"dismissed": True})}
    method, url, body = bodies[route]
    client = world.as_admin()
    sent = post_json if method == "post" else put_json
    assert sent(client, url, body).status_code in (200, 201, 204)

    forged = bodies[route]
    url = forged[1].replace(sid, other)
    before = len(people_of(db_url, world.home.first))
    got = sent(client, url, forged[2], headers)
    assert got.status_code == 403
    assert got.json()["code"] == "forbidden"
    assert len(people_of(db_url, world.home.first)) == before
    assert not world.waiting()[other]["dismissed"] if route != "add" else True


def test_the_list_names_a_refused_sign_in_by_its_hash_prefix_and_never_serves_the_sub(world: World) -> None:
    assert world.waiting() == {}
    sid = world.stranger(STRANGER, "zqStranger")
    assert len(sid) == 12 and sid == sub_hash(STRANGER)[:12]
    got = world.as_admin().get("/api/signins/waiting")
    assert got.status_code == 200
    (row,) = got.json()["signins"]
    assert row["signin_id"] == sid and row["username"] == "zqStranger" and row["dismissed"] is False
    for secret in (STRANGER, sub_hash(STRANGER)):
        assert secret not in got.text
    assert STRANGER not in world.as_admin().get("/api/signins/waiting", params={"include_dismissed": "true"}).text


def test_the_list_is_most_recently_tried_first(world: World) -> None:
    older, newer = world.stranger(STRANGER), world.stranger(OTHER)
    ids = [s["signin_id"] for s in world.as_admin().get("/api/signins/waiting").json()["signins"]]
    assert ids == [newer, older]
    world.stranger(STRANGER)
    ids = [s["signin_id"] for s in world.as_admin().get("/api/signins/waiting").json()["signins"]]
    assert ids == [older, newer]


def test_mapping_to_an_existing_person_lets_the_next_sign_in_in_as_them(world: World, db_url: str) -> None:
    sid = world.stranger(STRANGER)
    assert world.try_signing_in(STRANGER) == "/?signin=unmapped"
    world.as_admin()
    mapped = post_json(world.client, f"/api/signins/waiting/{sid}/map", {"person_id": world.home.cy})
    assert mapped.status_code == 200
    assert (mapped.json()["id"], mapped.json()["household_id"], mapped.json()["name"]) == (
        world.home.cy, world.home.first, "Cy")
    assert world.try_signing_in(STRANGER) == "/"
    assert world.client.get("/api/me").json()["person"]["id"] == world.home.cy
    assert has_account(db_url, STRANGER)


def test_mapping_with_a_name_adds_a_person_of_the_admins_household_who_is_no_admin(world: World, db_url: str) -> None:
    sid = world.stranger(STRANGER)
    before = {p[0] for p in people_of(db_url, world.home.first)}
    mapped = post_json(world.client, f"/api/signins/waiting/{sid}/map", {"name": "Eve"})
    assert mapped.status_code == 200
    person = mapped.json()
    assert (person["name"], person["household_id"], person["admin"]) == ("Eve", world.home.first, False)
    assert {p[0] for p in people_of(db_url, world.home.first)} == before | {person["id"]}
    assert world.try_signing_in(STRANGER) == "/"
    me = world.client.get("/api/me").json()["person"]
    assert (me["id"], me["household_id"]) == (person["id"], world.home.first)


def test_a_person_of_another_household_is_404_and_nothing_is_created(world: World, db_url: str) -> None:
    sid, other = world.stranger(STRANGER), world.stranger(OTHER)
    assert post_json(world.client, f"/api/signins/waiting/{other}/map", {"person_id": world.home.ben}).status_code == 200
    everyone = all_people(db_url)
    got = post_json(world.client, f"/api/signins/waiting/{sid}/map", {"person_id": world.home.kim})
    assert got.status_code == 404 and got.json()["code"] == "not_found"
    assert all_people(db_url) == everyone
    assert not has_account(db_url, STRANGER)
    assert sid in world.waiting()
    assert world.try_signing_in(STRANGER) == "/?signin=unmapped"


def test_a_person_who_does_not_exist_is_404(world: World, db_url: str) -> None:
    sid = world.stranger(STRANGER)
    got = post_json(world.client, f"/api/signins/waiting/{sid}/map", {"person_id": 999999})
    assert got.status_code == 404
    assert sid in world.waiting() and not has_account(db_url, STRANGER)


@pytest.mark.parametrize("body", [{}, {"person_id": None, "name": None}, {"person_id": 1, "name": "Eve"}])
def test_naming_both_a_person_and_a_name_or_neither_is_422_and_changes_nothing(world: World, db_url: str,
                                                                                body: dict[str, object]) -> None:
    sid, other = world.stranger(STRANGER), world.stranger(OTHER)
    ok = post_json(world.client, f"/api/signins/waiting/{other}/map", {"person_id": world.home.ben})
    assert ok.status_code == 200
    body = {k: (world.home.cy if k == "person_id" and v else v) for k, v in body.items()}
    before = all_people(db_url)
    assert post_json(world.client, f"/api/signins/waiting/{sid}/map", body).status_code == 422
    assert all_people(db_url) == before and not has_account(db_url, STRANGER)
    assert sid in world.waiting()


@pytest.mark.parametrize("body", [{"name": ""}, {"name": "   "}])
def test_a_blank_name_on_a_map_is_422(world: World, db_url: str, body: dict[str, str]) -> None:
    sid = world.stranger(STRANGER)
    before = all_people(db_url)
    assert post_json(world.client, f"/api/signins/waiting/{sid}/map", body).status_code == 422
    assert all_people(db_url) == before and sid in world.waiting()


def test_a_mapped_sign_in_leaves_the_list_and_mapping_it_again_is_404(world: World, db_url: str) -> None:
    sid, other = world.stranger(STRANGER), world.stranger(OTHER)
    assert set(world.waiting()) == {sid, other}
    assert post_json(world.client, f"/api/signins/waiting/{sid}/map", {"person_id": world.home.ben}).status_code == 200
    assert set(world.waiting()) == {other}
    assert sid not in world.waiting(include_dismissed=True)
    before = all_people(db_url)
    for body in ({"name": "Again"}, {"person_id": world.home.cy}):
        got = post_json(world.client, f"/api/signins/waiting/{sid}/map", body)
        assert got.status_code == 404 and got.json()["code"] == "not_found"
    assert put_json(world.client, f"/api/signins/waiting/{sid}/dismissed", {"dismissed": True}).status_code == 404
    assert all_people(db_url) == before
    assert world.try_signing_in(STRANGER) == "/"
    assert world.client.get("/api/me").json()["person"]["id"] == world.home.ben


def test_an_id_no_sign_in_waits_under_is_404_and_a_malformed_one_422(world: World, db_url: str) -> None:
    sid = world.stranger(STRANGER)
    assert post_json(world.client, f"/api/signins/waiting/{sid}/map", {"name": "Eve"}).status_code == 200
    unknown = signin_id("never-tried")
    before = all_people(db_url)
    assert put_json(world.client, f"/api/signins/waiting/{unknown}/dismissed", {"dismissed": True}).status_code == 404
    assert put_json(world.client, f"/api/signins/waiting/{unknown}/dismissed", {"dismissed": False}).status_code == 404
    assert post_json(world.client, f"/api/signins/waiting/{unknown}/map", {"name": "Eve"}).status_code == 404
    for bad in ("nothex", "ABCDEF012345", "abc"):
        assert put_json(world.client, f"/api/signins/waiting/{bad}/dismissed", {"dismissed": True}).status_code == 422
    assert all_people(db_url) == before


def test_a_dismissed_sign_in_stays_off_the_list_when_it_tries_again_and_comes_back_when_restored(world: World) -> None:
    sid, other = world.stranger(STRANGER), world.stranger(OTHER)
    assert set(world.waiting()) == {sid, other}
    done = put_json(world.client, f"/api/signins/waiting/{sid}/dismissed", {"dismissed": True})
    assert done.status_code == 204
    assert set(world.waiting()) == {other}
    assert world.waiting(include_dismissed=True)[sid]["dismissed"] is True

    assert world.try_signing_in(STRANGER) == "/?signin=unmapped"
    assert set(world.waiting()) == {other}
    assert world.waiting(include_dismissed=True)[sid]["dismissed"] is True
    assert world.waiting(include_dismissed=True)[other]["dismissed"] is False

    restored = put_json(world.as_admin(), f"/api/signins/waiting/{sid}/dismissed", {"dismissed": False})
    assert restored.status_code == 204
    assert set(world.waiting()) == {sid, other}
    assert world.waiting()[sid]["dismissed"] is False


def test_dismissing_twice_is_still_204_and_gives_the_account_no_person(world: World, db_url: str) -> None:
    sid = world.stranger(STRANGER)
    for _ in range(2):
        assert put_json(world.client, f"/api/signins/waiting/{sid}/dismissed", {"dismissed": True}).status_code == 204
    assert not has_account(db_url, STRANGER)
    assert world.try_signing_in(STRANGER) == "/?signin=unmapped"


def test_an_admin_adds_a_person_to_their_household_who_is_no_admin(world: World, db_url: str) -> None:
    other_household = people_of(db_url, world.home.other)
    got = post_json(world.as_admin(), "/api/people", {"name": "  Dee  "})
    assert got.status_code == 201
    person = got.json()
    assert (person["name"], person["household_id"], person["admin"]) == ("Dee", world.home.first, False)
    listed = world.client.get("/api/people").json()["people"]
    assert person["id"] in {p["id"] for p in listed}
    assert people_of(db_url, world.home.other) == other_household


@pytest.mark.parametrize("body", [{"name": ""}, {"name": "   "}, {"name": "x" * 81}, {}, {"name": "Dee", "admin": True}])
def test_a_blank_or_oversized_name_or_an_extra_field_is_422_and_adds_nobody(world: World, db_url: str,
                                                                            body: dict[str, object]) -> None:
    assert post_json(world.as_admin(), "/api/people", {"name": "Dee"}).status_code == 201
    before = all_people(db_url)
    assert post_json(world.client, "/api/people", body).status_code == 422
    assert all_people(db_url) == before
