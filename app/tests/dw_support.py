"""The world the device-change route suites share: a household with an admin and a plain member, another household
with its own admin, and one client that is signed in as whoever a test names. Devices are inserted straight into the
database so a route is judged against rows it did not make."""

import hashlib
import secrets
from collections.abc import Generator
from dataclasses import dataclass

import psycopg
import pytest
from ashley.api.person import SESSION_COOKIE
from ashley.main import create_app
from ashley.people import admin
from ashley.settings import Settings
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar
from fastapi.testclient import TestClient

PUBLIC = "https://ashley.test"
ORIGIN = {"origin": PUBLIC}


@dataclass(frozen=True)
class World:
    home: int
    other: int
    admin_token: str
    member_token: str
    other_admin_token: str
    url: str


def _session(conn: psycopg.Connection, person: int, household: int, sub: str) -> str:
    account = admin.add_account(conn, person, "oidc", sub)
    token = secrets.token_urlsafe(16)
    conn.execute("INSERT INTO sessions (token_sha256, account_id, household_id, expires_at) "
                 "VALUES (%s, %s, %s, now() + interval '1 day')",
                 (hashlib.sha256(token.encode()).digest(), account, household))
    return token


@pytest.fixture
def world(db_url: str) -> World:
    with psycopg.connect(db_url) as conn:
        home, other = admin.add_household(conn, "home", "America/Denver"), admin.add_household(conn, "other", "UTC")
        alana, sam, kim = (admin.add_person(conn, home, "Alana"), admin.add_person(conn, home, "Sam"),
                          admin.add_person(conn, other, "Kim"))
        conn.execute("UPDATE people SET admin = true WHERE id IN (%s, %s)", (alana, kim))
        return World(home, other, _session(conn, alana, home, "sub-alana"), _session(conn, sam, home, "sub-sam"),
                     _session(conn, kim, other, "sub-kim"), db_url)


@pytest.fixture
def client(db_url: str, world: World) -> Generator[TestClient]:
    app = create_app(Settings(database_url=db_url, build_version="t", public_url=PUBLIC))
    with TestClient(app, base_url=PUBLIC, follow_redirects=False) as c:
        yield c


def as_(client: TestClient, token: str) -> None:
    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE, token, domain="ashley.test")


def device(url: str, household_id: int, medium: str = "spoken", extra: str = "", values: str = "") -> int:
    """An unrevoked device; `extra` and `values` add columns (a host, a Discord server, a capability)."""
    return int(scalar(url, f"INSERT INTO devices (household_id, name, place, audience, medium, kind, token_sha256{extra}) "
                           f"VALUES (%s, 'dev', 'kitchen', 'present', %s, 'command', sha256(%s::bytea){values}) "
                           "RETURNING id", (household_id, medium, secrets.token_bytes(8))))


def text_screen(url: str, household_id: int) -> int:
    return device(url, household_id, "text")


def revoke_in_db(url: str, device_id: int) -> None:
    scalar(url, "UPDATE devices SET revoked_at = now() WHERE id = %s RETURNING id", (device_id,))


def row(url: str, device_id: int) -> str:
    """The whole row as text, to tell that nothing in it changed."""
    return str(scalar(url, "SELECT d::text FROM devices d WHERE id = %s", (device_id,)))


def count(url: str) -> int:
    return int(scalar(url, "SELECT count(*) FROM devices"))


ADD = {"name": "tablet", "place": "hall", "audience": "household", "medium": "text", "kind": "chat"}
