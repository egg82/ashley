"""Blind contract tests of `PUT /api/connections/{id}/house-device`: an admin makes one of the household's plain devices
its Home Assistant, read back through the Devices list; a satellite, a Discord server, a device that takes controls, or a
device the household does not have (or that was revoked) is refused and nothing changes."""

import pytest
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar
from cp_support import ORIGIN, ROOM_A1, SERVER_A, World, as_, device, forms, snapshot
from cp_support import client as client, guilds as guilds
from fastapi.testclient import TestClient


def _put(c: TestClient, w: World, device_id: object) -> int:
    return c.put(f"/api/connections/{w.house}/house-device", json={"device_id": device_id}, headers=ORIGIN).status_code


def _listed(c: TestClient) -> dict[int, str]:
    got = c.get("/api/devices")
    assert got.status_code == 200
    return {d["id"]: d["form"] for d in got.json()["devices"]}


def test_an_admin_makes_a_plain_device_the_house_and_the_devices_list_shows_it(client: tuple[TestClient, World]) -> None:
    c, w = client
    plain, other = device(w.url, w.home, "plain"), device(w.url, w.home, "tablet")
    assert _listed(c) == {plain: "other", other: "other"}
    put = c.put(f"/api/connections/{w.house}/house-device", json={"device_id": plain}, headers=ORIGIN)
    assert put.status_code == 200 and put.json() == {"device_id": plain}
    assert _listed(c) == {plain: "house", other: "other"} and forms(w.url, w.home) == {plain: "house", other: "other"}
    assert _put(c, w, plain) == 200 and _listed(c)[plain] == "house"


def test_a_member_cannot_set_the_house_device(client: tuple[TestClient, World]) -> None:
    c, w = client
    plain = device(w.url, w.home, "plain")
    as_(c, w.sam)
    refused = c.put(f"/api/connections/{w.house}/house-device", json={"device_id": plain}, headers=ORIGIN)
    assert refused.status_code == 403 and refused.json()["code"] == "admin_only"
    assert _listed(c)[plain] == "other"
    as_(c, w.alana)
    assert _put(c, w, plain) == 200 and _listed(c)[plain] == "house"


def test_another_households_device_or_one_that_does_not_exist_or_was_revoked_is_not_found(
        client: tuple[TestClient, World]) -> None:
    c, w = client
    mine, theirs, gone = device(w.url, w.home, "mine"), device(w.url, w.other, "theirs"), device(w.url, w.home, "old")
    scalar(w.url, "UPDATE devices SET revoked_at = now() WHERE id = %s RETURNING id", (gone,))
    before = snapshot(w.url)
    for bad in (theirs, gone, 99999):
        refused = c.put(f"/api/connections/{w.house}/house-device", json={"device_id": bad}, headers=ORIGIN)
        assert refused.status_code == 404 and refused.json()["code"] == "not_found"
    assert snapshot(w.url) == before
    assert _put(c, w, mine) == 200


def test_a_satellite_a_discord_server_or_a_device_that_takes_controls_is_refused_and_nothing_changes(
        client: tuple[TestClient, World]) -> None:
    c, w = client
    sat = device(w.url, w.home, "sat", ", esphome_host", ", 'sat.local'")
    server = device(w.url, w.home, "server", ", discord_guild_id, discord_home_channel_id", f", {SERVER_A}, {ROOM_A1}")
    tablet = device(w.url, w.home, "tablet", ", capabilities", ", ARRAY['controls']", medium="text")
    plain = device(w.url, w.home, "plain")
    before = snapshot(w.url)
    for wired in (sat, server, tablet):
        refused = c.put(f"/api/connections/{w.house}/house-device", json={"device_id": wired}, headers=ORIGIN)
        assert refused.status_code == 409 and refused.json()["code"] == "refused", wired
    assert snapshot(w.url) == before and "house" not in _listed(c).values()
    assert _put(c, w, plain) == 200


@pytest.mark.parametrize("body", [{}, {"device_id": 0}, {"device_id": -3}, {"device_id": "x"},
                                  {"device_id": 1, "extra": True}])
def test_a_body_outside_its_schema_is_a_validation_error(client: tuple[TestClient, World],
                                                         body: dict[str, object]) -> None:
    c, w = client
    plain = device(w.url, w.home, "plain")
    before = snapshot(w.url)
    assert c.put(f"/api/connections/{w.house}/house-device", json=body, headers=ORIGIN).status_code == 422
    assert snapshot(w.url) == before
    assert _put(c, w, plain) == 200
