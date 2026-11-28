"""The household-people routes' blind suite shares this: the admin-role deployment (household 1 with Ana the admin and
Ben and Cy members, household 2 with Kim), the app over it with a fake provider, strangers whose sign-in is refused, and
reads of the database the routes change."""

import hashlib
from collections.abc import Callable, Generator
from dataclasses import dataclass
from typing import Any

import psycopg
import pytest
from admin_role_support import ORIGIN, Deployment, admins as admins, app_client, as_browser, deployment, set_admin, sign_in
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from fastapi.testclient import TestClient
from httpx2 import Response
from signin_support import FakeIdp

Call = Callable[[TestClient, str], Response]


@dataclass
class World:
    client: TestClient
    home: Deployment
    fake: FakeIdp
    admin_token: str
    member_token: str

    def as_admin(self) -> TestClient:
        as_browser(self.client, self.admin_token)
        return self.client

    def as_member(self) -> TestClient:
        as_browser(self.client, self.member_token)
        return self.client

    def stranger(self, sub: str, username: str = "zqStranger") -> str:
        """An account no person has tries to sign in and is refused; answers its `signin_id`. The admin's browser is
        back afterwards."""
        self.client.cookies.clear()
        self.fake.sub, self.fake.username, self.fake.claims = sub, username, {}
        started = self.client.get("/api/auth/signin", params={"next": "/"})
        code, state = self.fake.authorize(started.headers["location"])
        done = self.client.get("/api/auth/callback", params={"code": code, "state": state})
        assert done.headers["location"] == "/?signin=unmapped", done.headers.get("location")
        self.as_admin()
        return signin_id(sub)

    def try_signing_in(self, sub: str) -> str:
        """Where a browser signing in as `sub` lands; leaves that browser's cookie in `client`."""
        self.client.cookies.clear()
        self.fake.sub, self.fake.claims = sub, {}
        started = self.client.get("/api/auth/signin", params={"next": "/"})
        code, state = self.fake.authorize(started.headers["location"])
        return self.client.get("/api/auth/callback", params={"code": code, "state": state}).headers["location"]

    def waiting(self, include_dismissed: bool = False) -> dict[str, dict[str, Any]]:
        query = {"include_dismissed": "true"} if include_dismissed else {}
        got = self.as_admin().get("/api/signins/waiting", params=query)
        assert got.status_code == 200, got.text
        return {s["signin_id"]: s for s in got.json()["signins"]}


def signin_id(sub: str) -> str:
    return hashlib.sha256(sub.encode()).hexdigest()[:12]


def sub_hash(sub: str) -> str:
    return hashlib.sha256(sub.encode()).hexdigest()


@pytest.fixture
def world(db_url: str) -> Generator[World]:
    home = deployment(db_url)
    set_admin(db_url, home.ana)
    fake = FakeIdp()
    for client in app_client(home.url, fake):
        admin_token = sign_in(client, fake, "sub-ana")
        member_token = sign_in(client, fake, "sub-ben")
        yield World(client, home, fake, admin_token, member_token)


def people_of(url: str, household: int) -> list[tuple[int, str, bool]]:
    with psycopg.connect(url) as conn:
        return [(r[0], r[1], r[2]) for r in conn.execute(
            "SELECT id, name, admin FROM people WHERE household_id = %s ORDER BY id", (household,)).fetchall()]


def all_people(url: str) -> int:
    with psycopg.connect(url) as conn:
        row = conn.execute("SELECT count(*) FROM people").fetchone()
    assert row
    return int(row[0])


def has_account(url: str, sub: str) -> bool:
    with psycopg.connect(url) as conn:
        return conn.execute("SELECT 1 FROM accounts WHERE system = 'oidc' AND external_id = %s", (sub,)).fetchone() is not None


def post_json(client: TestClient, url: str, body: Any, headers: dict[str, str] | None = None) -> Response:
    return client.post(url, json=body, headers=ORIGIN if headers is None else headers)


def put_json(client: TestClient, url: str, body: Any, headers: dict[str, str] | None = None) -> Response:
    return client.put(url, json=body, headers=ORIGIN if headers is None else headers)
