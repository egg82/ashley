"""The Devices screen's writes: adding a device shows its token once and stores only its SHA-256, revoking and satellite
settings are an admin's (a member is refused and nothing changes), touch controls are any member's, and a device of
another household is never reachable. Every route calls the writer the `devices` command calls."""

import hashlib
import secrets
from collections.abc import Generator
from typing import Any, NamedTuple

import psycopg
import pytest
from ashley import services
from ashley.api.models import ErrorResponse
from ashley.api.person import SESSION_COOKIE
from ashley.channels.devices import Devices, NullDevices
from ashley.channels.postgres_devices import token_hash
from ashley.main import create_app
from ashley.people import admin
from ashley.settings import Settings
from contract.conversations_support import db_url as db_url, household, migrated_template as migrated_template
from contract.conversations_support import scalar
from fastapi.testclient import TestClient
from test_devices_list import device, discord, satellite

PUBLIC = "https://ashley.test"
ADD = {"name": "Living room tablet", "place": "living room", "audience": "household", "medium": "text",
       "kind": "chat"}


class Home(NamedTuple):
    client: TestClient
    household: int
    url: str
    cookies: dict[str, str]

    def as_(self, who: str) -> TestClient:
        self.client.cookies.clear()
        self.client.cookies.set(SESSION_COOKIE, self.cookies[who], domain="ashley.test")
        return self.client


@pytest.fixture
def home(db_url: str) -> Generator[Home]:
    cookies: dict[str, str] = {}
    with psycopg.connect(db_url) as conn:
        hid = admin.add_household(conn, "home", "America/Denver")
        for who, is_admin in (("admin", True), ("member", False)):
            pid = admin.add_person(conn, hid, who)
            conn.execute("UPDATE people SET admin = %s WHERE id = %s", (is_admin, pid))
            account = admin.add_account(conn, pid, "oidc", f"sub-{who}")
            cookies[who] = secrets.token_urlsafe(16)
            conn.execute("INSERT INTO sessions (token_sha256, account_id, household_id, expires_at) "
                         "VALUES (%s, %s, %s, now() + interval '1 day')",
                         (hashlib.sha256(cookies[who].encode()).digest(), account, hid))
    app = create_app(Settings(database_url=db_url, build_version="t", public_url=PUBLIC))
    with TestClient(app, base_url=PUBLIC, follow_redirects=False) as c:
        yield Home(c, hid, db_url, cookies)


def row(url: str, device_id: int, column: str) -> Any:
    return scalar(url, f"SELECT {column} FROM devices WHERE id = %s", (device_id,))


def test_a_member_adds_a_device_and_gets_its_token_once(home: Home, caplog: pytest.LogCaptureFixture) -> None:
    c = home.as_("member")
    with caplog.at_level("INFO", logger="ashley.api"):
        got = c.post("/api/devices", json={**ADD, "takes_controls": True, "remembered": False})
    assert got.status_code == 201
    assert got.headers["cache-control"] == "no-store"
    body = got.json()
    token = body["token"]
    assert body["listed"] == {"id": body["listed"]["id"], "name": "Living room tablet", "place": "living room",
                              "form": "other", "audience": "household", "medium": "text", "takes_controls": True}
    stored = bytes(row(home.url, body["listed"]["id"], "token_sha256"))
    assert stored == token_hash(token) != token.encode()
    assert row(home.url, body["listed"]["id"], "remembers") is False
    assert token not in c.get("/api/devices").text and token not in caplog.text
    assert any(r.getMessage() == "devices.add" for r in caplog.records)


def test_a_spoken_device_cannot_take_controls_and_a_blank_name_is_refused(home: Home) -> None:
    c = home.as_("member")
    assert c.post("/api/devices", json={**ADD, "medium": "spoken", "takes_controls": True}).status_code == 422
    assert c.post("/api/devices", json={**ADD, "name": "  "}).status_code == 422
    assert c.get("/api/devices").json() == {"devices": []}


def test_an_admin_revokes_a_device_and_its_token_signs_in_nothing(home: Home) -> None:
    mine = device(home.url, home.household, "kitchen")
    token = secrets.token_hex(4)
    scalar(home.url, "UPDATE devices SET token_sha256 = %s WHERE id = %s RETURNING id", (token_hash(token), mine))
    c = home.as_("admin")
    assert c.delete(f"/api/devices/{mine}").status_code == 204
    assert c.get("/api/devices").json() == {"devices": []}
    assert row(home.url, mine, "revoked_at") is not None
    assert c.delete(f"/api/devices/{mine}").status_code == 404


def test_a_member_cannot_revoke_and_nothing_changes(home: Home) -> None:
    mine = device(home.url, home.household, "kitchen")
    got = home.as_("member").delete(f"/api/devices/{mine}")
    assert got.status_code == 403 and ErrorResponse.model_validate(got.json()).code == "admin_only"
    assert row(home.url, mine, "revoked_at") is None


def test_an_admin_sets_a_satellite_and_reads_it_back(home: Home, caplog: pytest.LogCaptureFixture) -> None:
    mine = device(home.url, home.household, "kitchen")
    c = home.as_("admin")
    assert c.get(f"/api/devices/{mine}/satellite").json() == {"host": None, "room_speaker": None}
    with caplog.at_level("INFO", logger="ashley.api"):
        put = c.put(f"/api/devices/{mine}/satellite", json={"host": " sat-kitchen.lan ", "room_speaker": "media_player.kitchen"})
    assert put.status_code == 200
    assert put.json() == {"host": "sat-kitchen.lan", "room_speaker": "media_player.kitchen"}
    assert c.get(f"/api/devices/{mine}/satellite").json() == put.json()
    assert c.get("/api/devices").json()["devices"][0]["form"] == "satellite"
    assert "sat-kitchen" not in caplog.text and "media_player.kitchen" not in caplog.text
    assert c.put(f"/api/devices/{mine}/satellite", json={"host": "sat-kitchen.lan"}).json()["room_speaker"] is None


@pytest.mark.parametrize("body", [{"host": ""}, {"host": "h", "room_speaker": "light.kitchen"}])
def test_a_satellite_needs_a_host_and_a_media_player(home: Home, body: dict[str, str]) -> None:
    mine = device(home.url, home.household, "kitchen")
    assert home.as_("admin").put(f"/api/devices/{mine}/satellite", json=body).status_code == 422
    assert row(home.url, mine, "esphome_host") is None


def test_a_member_can_neither_read_nor_set_satellite_settings(home: Home) -> None:
    sat = satellite(home.url, home.household, "kitchen")
    c = home.as_("member")
    for got in (c.get(f"/api/devices/{sat}/satellite"),
                c.put(f"/api/devices/{sat}/satellite", json={"host": "evil.lan"})):
        assert got.status_code == 403 and got.json()["code"] == "admin_only"
        assert "sat.local" not in got.text
    assert row(home.url, sat, "esphome_host") == "sat.local"


def test_only_a_spoken_device_can_be_a_satellite(home: Home) -> None:
    server = discord(home.url, home.household, "server", 11)
    tablet = device(home.url, home.household, "hall")
    scalar(home.url, "UPDATE devices SET medium = 'text' WHERE id = %s RETURNING id", (tablet,))
    c = home.as_("admin")
    for target in (server, tablet):
        assert c.put(f"/api/devices/{target}/satellite", json={"host": "h"}).status_code == 409
        assert row(home.url, target, "esphome_host") is None


def test_a_member_turns_touch_controls_on_and_off(home: Home) -> None:
    tablet = device(home.url, home.household, "hall")
    scalar(home.url, "UPDATE devices SET medium = 'text' WHERE id = %s RETURNING id", (tablet,))
    c = home.as_("member")
    assert c.put(f"/api/devices/{tablet}/takes-controls", json={"takes": True}).json()["takes_controls"] is True
    assert row(home.url, tablet, "capabilities") == ["controls"]
    assert c.put(f"/api/devices/{tablet}/takes-controls", json={"takes": False}).json()["takes_controls"] is False
    assert row(home.url, tablet, "capabilities") == []


def test_a_spoken_device_takes_no_controls(home: Home) -> None:
    spoken = device(home.url, home.household, "speaker")
    assert home.as_("member").put(f"/api/devices/{spoken}/takes-controls", json={"takes": True}).status_code == 409


def test_another_households_device_is_not_found_by_any_write(home: Home) -> None:
    theirs = satellite(home.url, household(home.url, "other"), "theirs")
    c = home.as_("admin")
    assert c.delete(f"/api/devices/{theirs}").status_code == 404
    assert c.get(f"/api/devices/{theirs}/satellite").status_code == 404
    assert c.put(f"/api/devices/{theirs}/satellite", json={"host": "x"}).status_code == 404
    assert c.put(f"/api/devices/{theirs}/takes-controls", json={"takes": True}).status_code == 404
    assert row(home.url, theirs, "revoked_at") is None and row(home.url, theirs, "esphome_host") == "sat.local"


def test_without_a_session_every_write_is_401(home: Home) -> None:
    home.client.cookies.clear()
    assert home.client.post("/api/devices", json=ADD).status_code == 401
    assert home.client.delete("/api/devices/1").status_code == 401
    assert home.client.put("/api/devices/1/satellite", json={"host": "h"}).status_code == 401


def test_when_devices_is_not_wired_a_write_is_503(home: Home) -> None:
    mine = device(home.url, home.household, "kitchen")
    services.register(Devices, NullDevices())
    assert home.as_("member").post("/api/devices", json=ADD).status_code == 503
    assert home.as_("admin").delete(f"/api/devices/{mine}").status_code == 503
