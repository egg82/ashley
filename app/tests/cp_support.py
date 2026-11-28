"""Blind contract tests of the Connections pickers (Discord's server and home channel, the house device) share this: two
households in a real database (the first's Alana is an admin and Sam a member; the second's Kim is an admin), the app
over it with a fake of the `Guilds` port and of Home Assistant's check, a Discord and a Home Assistant connection made
through the real routes, and devices made and read straight in the database. The contract is `openapi.json`, the new
routes' docstrings, `admin_gate` and the `Guilds` port."""

import asyncio
import hashlib
import secrets
from collections.abc import Generator
from dataclasses import dataclass, field

import psycopg
import pytest
from ashley import services
from ashley.api.person import SESSION_COOKIE
from ashley.channels.discord import token_kind
from ashley.channels.discord.guilds import Guilds, GuildsFailed, Named, Reason
from ashley.channels.model import DiscordServer
from ashley.channels.postgres_devices import PostgresDevices
from ashley.connections.connections import Connections
from ashley.db.pool import PoolDatabase
from ashley.home_assistant.homes import Home, Homes
from ashley.main import create_app
from ashley.people import admin
from ashley.settings import Settings
from contract.conversations_support import scalar
from fastapi.testclient import TestClient

PUBLIC = "https://ashley.test"
ORIGIN = {"origin": PUBLIC}
ELSEWHERE = {"origin": "https://elsewhere.test"}
APP_KEY = "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8="
SERVER_A, SERVER_B = 111111111111111111, 222222222222222222
ROOM_A1, ROOM_A2, ROOM_B1 = 1010101010101, 1020202020202, 2010101010101
NAMES = ("Guild Alpha Secret", "Guild Beta Secret", "alpha-lounge-secret", "alpha-den-secret", "beta-hall-secret")


@dataclass
class FakeGuilds(Guilds):
    """The bot sees server A (rooms A1, A2) and server B (room B1). `down` makes every read fail with that reason."""

    down: Reason | None = None
    asked: int = 0
    rooms: dict[int, list[Named]] = field(default_factory=lambda: {
        SERVER_A: [Named(ROOM_A1, NAMES[2]), Named(ROOM_A2, NAMES[3])], SERVER_B: [Named(ROOM_B1, NAMES[4])]})
    names: dict[int, str] = field(default_factory=lambda: {SERVER_A: NAMES[0], SERVER_B: NAMES[1]})

    async def servers(self) -> list[Named]:
        self.asked += 1
        if self.down:
            raise GuildsFailed(self.down)
        return [Named(i, n) for i, n in self.names.items()]

    async def channels(self, guild_id: int) -> list[Named]:
        self.asked += 1
        if self.down:
            raise GuildsFailed(self.down)
        if guild_id not in self.rooms:
            raise GuildsFailed("not_found")
        return list(self.rooms[guild_id])


class FakeHomes(Homes):
    async def of(self, household_id: int) -> Home | None:
        return None

    async def check(self, base_url: str, token: str) -> None:
        return None


@dataclass(frozen=True)
class World:
    url: str
    home: int
    other: int
    alana: str
    sam: str
    kim: str
    discord: int
    house: int
    other_house: int
    guilds: FakeGuilds


def _session(conn: psycopg.Connection, person: int, household: int) -> str:
    account = admin.add_account(conn, person, "oidc", f"sub-{person}")
    token = secrets.token_urlsafe(16)
    conn.execute("INSERT INTO sessions (token_sha256, account_id, household_id, expires_at) "
                 "VALUES (%s, %s, %s, now() + interval '1 day')",
                 (hashlib.sha256(token.encode()).digest(), account, household))
    return token


def device(url: str, household: int, name: str, extra: str = "", values: str = "", medium: str = "spoken") -> int:
    return int(scalar(url, f"INSERT INTO devices (household_id, name, place, audience, medium, kind, token_sha256{extra}) "
                           f"VALUES (%s, %s, 'kitchen', 'present', '{medium}', 'command', sha256(%s::bytea){values}) "
                           "RETURNING id", (household, name, secrets.token_bytes(8))))


def as_(client: TestClient, token: str | None) -> None:
    client.cookies.clear()
    if token:
        client.cookies.set(SESSION_COOKIE, token, domain="ashley.test")


def add_connection(client: TestClient, kind: str, body: dict[str, str]) -> int:
    made = client.post("/api/connections", json={"kind": kind, "label": "", **body}, headers=ORIGIN)
    assert made.status_code == 201, made.text
    row: int = made.json()["id"]
    return row


@pytest.fixture
def guilds() -> FakeGuilds:
    return FakeGuilds()


@pytest.fixture
def client(db_url: str, guilds: FakeGuilds, monkeypatch: pytest.MonkeyPatch) -> Generator[tuple[TestClient, World]]:
    async def answered(http: object, url: str, headers: dict[str, str]) -> None:
        return None
    monkeypatch.setattr(token_kind, "answered", answered)
    with psycopg.connect(db_url) as conn:
        home, other = admin.add_household(conn, "home", "UTC"), admin.add_household(conn, "other", "UTC")
        alana, sam, kim = (admin.add_person(conn, home, "Alana"), admin.add_person(conn, home, "Sam"),
                          admin.add_person(conn, other, "Kim"))
        conn.execute("UPDATE people SET admin = true WHERE id IN (%s, %s)", (alana, kim))
        tokens = (_session(conn, alana, home), _session(conn, sam, home), _session(conn, kim, other))
    services.unregister(Connections)
    app = create_app(Settings(database_url=db_url, build_version="t", public_url=PUBLIC, connections_key=APP_KEY))
    with TestClient(app, base_url=PUBLIC, follow_redirects=False) as c:
        services.register(Guilds, guilds)
        services.register(Homes, FakeHomes())
        as_(c, tokens[0])
        discord = add_connection(c, "discord", {"token": "bot-token-0001"})
        house = add_connection(c, "home_assistant", {"base_url": "https://ha.test", "token": "ha-token-0001"})
        as_(c, tokens[2])
        other_house = add_connection(c, "home_assistant", {"base_url": "https://ha2.test", "token": "ha-token-0002"})
        as_(c, tokens[0])
        yield c, World(db_url, home, other, tokens[0], tokens[1], tokens[2], discord, house, other_house, guilds)
    services.unregister(Guilds)
    services.unregister(Homes)
    services.unregister(Connections)


def discord_servers(url: str) -> list[DiscordServer]:
    """Every Discord server device, through the `Devices` service."""
    async def scenario() -> list[DiscordServer]:
        database = PoolDatabase(url)
        await database.open()
        try:
            return await PostgresDevices(database).discord_servers()
        finally:
            await database.close()
    return asyncio.run(scenario())


def forms(url: str, household: int) -> dict[int, str]:
    """The household's unrevoked devices' forms, through the `Devices` service."""
    async def scenario() -> dict[int, str]:
        database = PoolDatabase(url)
        await database.open()
        try:
            return {d.device.id: d.form for d in await PostgresDevices(database).of_household(household)}
        finally:
            await database.close()
    return asyncio.run(scenario())


def device_count(url: str, household: int) -> int:
    return int(scalar(url, "SELECT count(*) FROM devices WHERE household_id = %s AND revoked_at IS NULL", (household,)))


def snapshot(url: str) -> list[tuple[object, ...]]:
    """Every device row's wiring, to say nothing changed."""
    with psycopg.connect(url) as conn:
        return conn.execute("SELECT id, household_id, discord_guild_id, discord_home_channel_id, house, revoked_at "
                            "FROM devices ORDER BY id").fetchall()


def pick(server: int, channel: int) -> dict[str, str]:
    return {"server_id": str(server), "home_channel_id": str(channel)}

