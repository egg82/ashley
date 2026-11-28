"""Who may change what: revoking a device and reading or setting its satellite are an admin's, and a member who asks gets
403 with the row untouched; takes-controls is any member's, for a plain text screen only."""

import pytest
from fastapi.testclient import TestClient

from dw_support import ORIGIN, World, as_, client as client, device, row, text_screen, world as world
from dw_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar

SAT = {"host": "sat.local", "room_speaker": "media_player.kitchen"}


def test_a_member_cannot_revoke_and_an_admin_can(client: TestClient, world: World) -> None:
    dev = device(world.url, world.home)
    before = row(world.url, dev)
    as_(client, world.member_token)
    got = client.delete(f"/api/devices/{dev}", headers=ORIGIN)
    assert got.status_code == 403 and got.json()["code"] == "admin_only"
    assert row(world.url, dev) == before
    as_(client, world.admin_token)
    assert client.delete(f"/api/devices/{dev}", headers=ORIGIN).status_code == 204
    assert scalar(world.url, "SELECT revoked_at IS NOT NULL FROM devices WHERE id = %s", (dev,)) is True


def test_a_member_cannot_set_the_satellite_and_an_admin_can(client: TestClient, world: World) -> None:
    dev = device(world.url, world.home)
    before = row(world.url, dev)
    as_(client, world.member_token)
    got = client.put(f"/api/devices/{dev}/satellite", json=SAT, headers=ORIGIN)
    assert got.status_code == 403 and got.json()["code"] == "admin_only"
    assert row(world.url, dev) == before
    as_(client, world.admin_token)
    done = client.put(f"/api/devices/{dev}/satellite", json=SAT, headers=ORIGIN)
    assert done.status_code == 200 and done.json() == SAT
    assert scalar(world.url, "SELECT esphome_host FROM devices WHERE id = %s", (dev,)) == "sat.local"


def test_a_member_cannot_read_the_satellite_and_an_admin_can(client: TestClient, world: World) -> None:
    dev = device(world.url, world.home)
    as_(client, world.admin_token)
    assert client.get(f"/api/devices/{dev}/satellite").json() == {"host": None, "room_speaker": None}
    client.put(f"/api/devices/{dev}/satellite", json=SAT, headers=ORIGIN)
    assert client.get(f"/api/devices/{dev}/satellite").json() == SAT
    as_(client, world.member_token)
    got = client.get(f"/api/devices/{dev}/satellite")
    assert got.status_code == 403 and got.json()["code"] == "admin_only"
    assert "sat.local" not in got.text


def test_the_satellite_is_for_a_spoken_device_and_a_speaker_must_be_a_media_player(
        client: TestClient, world: World) -> None:
    as_(client, world.admin_token)
    spoken, text = device(world.url, world.home), text_screen(world.url, world.home)
    assert client.put(f"/api/devices/{spoken}/satellite", json={"host": "h.local"}, headers=ORIGIN).status_code == 200
    before = row(world.url, spoken)
    for speaker in ("light.kitchen", "media_player.", "media_player.Kitchen", "kitchen"):
        got = client.put(f"/api/devices/{spoken}/satellite", json={"host": "x.local", "room_speaker": speaker},
                         headers=ORIGIN)
        assert got.status_code == 422, speaker
    assert row(world.url, spoken) == before
    before = row(world.url, text)
    got = client.put(f"/api/devices/{text}/satellite", json=SAT, headers=ORIGIN)
    assert got.status_code == 409 and got.json()["code"] == "refused"
    assert row(world.url, text) == before


def test_a_member_sets_whether_a_text_screen_takes_controls(client: TestClient, world: World) -> None:
    dev = text_screen(world.url, world.home)
    as_(client, world.member_token)
    on = client.put(f"/api/devices/{dev}/takes-controls", json={"takes": True}, headers=ORIGIN)
    assert on.status_code == 200 and on.json()["id"] == dev and on.json()["takes_controls"] is True
    assert client.get("/api/devices").json()["devices"][0]["takes_controls"] is True
    off = client.put(f"/api/devices/{dev}/takes-controls", json={"takes": False}, headers=ORIGIN)
    assert off.status_code == 200 and off.json()["takes_controls"] is False
    assert client.get("/api/devices").json()["devices"][0]["takes_controls"] is False


@pytest.mark.parametrize("kind", ["spoken", "satellite", "discord"])
def test_a_device_that_is_not_a_plain_text_screen_takes_no_controls(
        client: TestClient, world: World, kind: str) -> None:
    as_(client, world.member_token)
    ok = text_screen(world.url, world.home)
    assert client.put(f"/api/devices/{ok}/takes-controls", json={"takes": True}, headers=ORIGIN).status_code == 200
    if kind == "spoken":
        dev = device(world.url, world.home)
    elif kind == "satellite":
        dev = device(world.url, world.home, "spoken", ", esphome_host", ", 'sat.local'")
    else:
        dev = device(world.url, world.home, "text", ", discord_guild_id, discord_home_channel_id", ", 11, 7")
    before = row(world.url, dev)
    got = client.put(f"/api/devices/{dev}/takes-controls", json={"takes": True}, headers=ORIGIN)
    assert got.status_code == 409 and got.json()["code"] == "refused"
    assert row(world.url, dev) == before
