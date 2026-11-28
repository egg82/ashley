"""Blind contract tests of the Connections pickers' gate and scoping: the five routes are an admin's alone, answer 401
without a session and 403 `forbidden` to a write from another site, and see only a connection of the right kind that
the person's household has. Each refusal is the control (the allowed request succeeds) and then the refusal."""

from collections.abc import Callable

import pytest
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from cp_support import (ELSEWHERE, NAMES, ORIGIN, ROOM_A1, SERVER_A, World, as_, device, device_count, discord_servers,
                        forms, pick, snapshot)
from cp_support import client as client, guilds as guilds
from fastapi.testclient import TestClient
import httpx2

Make = Callable[[TestClient, World], httpx2.Response]
ROUTES: dict[str, Make] = {
    "read": lambda c, w: c.get(f"/api/connections/{w.discord}/discord"),
    "servers": lambda c, w: c.get(f"/api/connections/{w.discord}/discord/servers"),
    "channels": lambda c, w: c.get(f"/api/connections/{w.discord}/discord/channels", params={"server": str(SERVER_A)}),
    "put_discord": lambda c, w: c.put(f"/api/connections/{w.discord}/discord", json=pick(SERVER_A, ROOM_A1),
                                      headers=ORIGIN),
    "put_house": lambda c, w: c.put(f"/api/connections/{w.house}/house-device",
                                    json={"device_id": PLAIN[w.url]}, headers=ORIGIN)}
PLAIN: dict[str, int] = {}


def _admin_only(response: httpx2.Response) -> bool:
    return response.status_code == 403 and response.json()["code"] == "admin_only"


@pytest.mark.parametrize("route", list(ROUTES))
def test_a_member_is_refused_with_admin_only_and_nothing_changes_or_leaks(client: tuple[TestClient, World],
                                                                          route: str) -> None:
    c, w = client
    PLAIN[w.url] = device(w.url, w.home, "plain")
    before, asked = snapshot(w.url), w.guilds.asked
    as_(c, w.sam)
    refused = ROUTES[route](c, w)
    assert _admin_only(refused), (refused.status_code, refused.text)
    assert not any(name in refused.text for name in NAMES)
    assert w.guilds.asked == asked and snapshot(w.url) == before
    as_(c, w.alana)
    allowed = ROUTES[route](c, w)
    assert allowed.status_code == 200, allowed.text
    assert (snapshot(w.url) != before) == route.startswith("put_")


@pytest.mark.parametrize("route", list(ROUTES))
def test_no_session_is_401(client: tuple[TestClient, World], route: str) -> None:
    c, w = client
    PLAIN[w.url] = device(w.url, w.home, "plain")
    assert ROUTES[route](c, w).status_code == 200
    as_(c, None)
    refused = ROUTES[route](c, w)
    assert refused.status_code == 401 and refused.json()["code"] == "unauthorized"
    assert not any(name in refused.text for name in NAMES)


@pytest.mark.parametrize("route", ["put_discord", "put_house"])
def test_a_write_from_another_site_is_forbidden_and_stores_nothing(client: tuple[TestClient, World],
                                                                   route: str) -> None:
    c, w = client
    plain = device(w.url, w.home, "plain")
    body = {"put_discord": pick(SERVER_A, ROOM_A1), "put_house": {"device_id": plain}}[route]
    path = {"put_discord": f"/api/connections/{w.discord}/discord",
            "put_house": f"/api/connections/{w.house}/house-device"}[route]
    before = snapshot(w.url)
    foreign = c.put(path, json=body, headers=ELSEWHERE)
    assert foreign.status_code == 403 and foreign.json()["code"] == "forbidden"
    assert snapshot(w.url) == before
    assert c.put(path, json=body, headers=ORIGIN).status_code == 200
    assert snapshot(w.url) != before


def test_a_connection_of_the_wrong_kind_is_not_found_on_every_route(client: tuple[TestClient, World]) -> None:
    c, w = client
    plain = device(w.url, w.home, "plain")
    assert c.get(f"/api/connections/{w.discord}/discord").status_code == 200
    assert c.get(f"/api/connections/{w.discord}/discord/servers").status_code == 200
    for path in ("discord", "discord/servers"):
        wrong = c.get(f"/api/connections/{w.house}/{path}")
        assert wrong.status_code == 404 and wrong.json()["code"] == "not_found"
    wrong = c.get(f"/api/connections/{w.house}/discord/channels", params={"server": str(SERVER_A)})
    assert wrong.status_code == 404
    wrong = c.put(f"/api/connections/{w.house}/discord", json=pick(SERVER_A, ROOM_A1), headers=ORIGIN)
    assert wrong.status_code == 404 and not discord_servers(w.url)
    wrong = c.put(f"/api/connections/{w.discord}/house-device", json={"device_id": plain}, headers=ORIGIN)
    assert wrong.status_code == 404 and forms(w.url, w.home)[plain] == "other"
    assert c.put(f"/api/connections/{w.house}/house-device", json={"device_id": plain}, headers=ORIGIN).status_code == 200


def test_a_connection_that_does_not_exist_is_not_found(client: tuple[TestClient, World]) -> None:
    c, _ = client
    for path in ("discord", "discord/servers"):
        assert c.get(f"/api/connections/9999/{path}").status_code == 404
    assert c.put("/api/connections/9999/house-device", json={"device_id": 1}, headers=ORIGIN).status_code == 404


def test_another_households_connection_is_not_found_even_for_an_admin(client: tuple[TestClient, World]) -> None:
    c, w = client
    plain = device(w.url, w.home, "plain")
    assert c.get(f"/api/connections/{w.discord}/discord").status_code == 200
    as_(c, w.kim)
    for path in ("discord", "discord/servers"):
        assert c.get(f"/api/connections/{w.discord}/{path}").status_code == 404
    assert c.get(f"/api/connections/{w.discord}/discord/channels", params={"server": str(SERVER_A)}).status_code == 404
    before = snapshot(w.url)
    refused = c.put(f"/api/connections/{w.discord}/discord", json=pick(SERVER_A, ROOM_A1), headers=ORIGIN)
    assert refused.status_code == 404
    refused = c.put(f"/api/connections/{w.house}/house-device", json={"device_id": plain}, headers=ORIGIN)
    assert refused.status_code == 404
    assert snapshot(w.url) == before and device_count(w.url, w.home) == 1


def test_an_admin_sets_the_house_device_of_their_own_household_only(client: tuple[TestClient, World]) -> None:
    c, w = client
    mine, theirs = device(w.url, w.home, "mine"), device(w.url, w.other, "theirs")
    as_(c, w.kim)
    refused = c.put(f"/api/connections/{w.other_house}/house-device", json={"device_id": mine}, headers=ORIGIN)
    assert refused.status_code == 404 and forms(w.url, w.home)[mine] == "other"
    assert c.put(f"/api/connections/{w.other_house}/house-device", json={"device_id": theirs},
                 headers=ORIGIN).status_code == 200
    assert forms(w.url, w.other)[theirs] == "house" and forms(w.url, w.home)[mine] == "other"
