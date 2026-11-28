"""Smoke tests for the Devices screen's writes: what the logs keep out (the token, a satellite's host and speaker), no
session, and an unwired service. The routes' contract is pinned by the blind suite, `test_dw_*.py`."""

import hashlib
import secrets
from collections.abc import Generator
from typing import Any, NamedTuple

import psycopg
import pytest
from ashley import services
from ashley.api.person import SESSION_COOKIE
from ashley.channels.devices import Devices, NullDevices
from ashley.channels.postgres_devices import token_hash
from ashley.main import create_app
from ashley.people import admin
from ashley.settings import Settings
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar
from fastapi.testclient import TestClient
from test_devices_list import device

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


def test_an_added_devices_token_reaches_no_log_and_no_list(home: Home, caplog: pytest.LogCaptureFixture) -> None:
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


def test_a_satellites_host_and_speaker_reach_no_log(home: Home, caplog: pytest.LogCaptureFixture) -> None:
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
