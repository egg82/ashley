"""`POST /api/devices` against the real app and database: any signed-in member adds a device, its token comes back once
and never reaches the database but as a SHA-256, and that token signs the device in until the device is revoked."""

import hashlib
from typing import Any

from fastapi.testclient import TestClient
from httpx2 import Response

from dw_support import ADD, ORIGIN, World, as_, client as client, count, row, world as world
from dw_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar


def add(client: TestClient, **over: object) -> Response:
    return client.post("/api/devices", json={**ADD, **over}, headers=ORIGIN)


class Made:
    """The `AddedDevice` body: the device as listed and its token."""

    def __init__(self, body: dict[str, Any]) -> None:
        self.listed: dict[str, Any] = body["listed"]
        self.token: str = body["token"]
        self.id: int = self.listed["id"]


def made_one(client: TestClient) -> Made:
    got = add(client)
    assert got.status_code == 201, got.text
    return Made(got.json())


def signs_in(client: TestClient, token: str) -> bool:
    got = client.post("/api/messages", json={"text": "hello"}, headers={"authorization": f"Bearer {token}"})
    return got.status_code != 401


def test_a_plain_member_adds_a_device_and_gets_its_token_once(client: TestClient, world: World) -> None:
    as_(client, world.member_token)
    got = add(client)
    assert got.status_code == 201, got.text
    assert "no-store" in got.headers["cache-control"]
    made = Made(got.json())
    assert made.token and made.listed["name"] == "tablet" and made.listed["medium"] == "text"
    listed = client.get("/api/devices").json()["devices"]
    assert [d["id"] for d in listed] == [made.id]
    assert made.token not in str(listed)
    assert str(scalar(world.url, "SELECT household_id FROM devices WHERE id = %s", (made.id,))) == str(world.home)


def test_the_database_holds_only_the_sha256_of_the_token(client: TestClient, world: World) -> None:
    as_(client, world.member_token)
    made = made_one(client)
    stored = scalar(world.url, "SELECT token_sha256 FROM devices WHERE id = %s", (made.id,))
    assert bytes(stored) == hashlib.sha256(made.token.encode()).digest()
    whole = row(world.url, made.id)
    assert made.token not in whole and made.token.encode().hex() not in whole


def test_the_token_signs_the_device_in_until_it_is_revoked(client: TestClient, world: World) -> None:
    as_(client, world.member_token)
    made = made_one(client)
    assert signs_in(client, made.token)
    assert not signs_in(client, made.token + "x")
    as_(client, world.admin_token)
    assert client.delete(f"/api/devices/{made.id}", headers=ORIGIN).status_code == 204
    assert not signs_in(client, made.token)


def test_each_add_makes_its_own_token(client: TestClient, world: World) -> None:
    as_(client, world.member_token)
    one, two = (made_one(client) for _ in range(2))
    assert one.token != two.token and one.id != two.id


def test_a_text_screen_may_take_controls_and_a_spoken_device_may_not(client: TestClient, world: World) -> None:
    as_(client, world.member_token)
    ok = add(client, takes_controls=True)
    assert ok.status_code == 201 and ok.json()["listed"]["takes_controls"] is True
    before = count(world.url)
    refused = add(client, medium="spoken", kind="command", takes_controls=True)
    assert refused.status_code == 422
    assert count(world.url) == before
    assert add(client, medium="spoken", kind="command").status_code == 201


def test_a_request_from_another_site_or_no_session_adds_nothing(client: TestClient, world: World) -> None:
    as_(client, world.member_token)
    assert add(client).status_code == 201
    before = count(world.url)
    evil = client.post("/api/devices", json=ADD, headers={"origin": "https://evil.test"})
    assert evil.status_code == 403 and evil.json()["code"] == "forbidden"
    client.cookies.clear()
    anon = add(client)
    assert anon.status_code == 401 and anon.json()["code"] == "unauthorized"
    assert count(world.url) == before
