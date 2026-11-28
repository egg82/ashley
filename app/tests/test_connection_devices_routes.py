"""The two connection choices that live on a device, through the real app: one smoke test per route. The Discord
connection's server and home channel are picked from what the bot sees and written by the writer `devices discord`
calls; the house device by the writer `devices house` calls. Admin only; a bot that cannot be asked is a 503, never an
empty list."""

import secrets

from collections.abc import Generator

import pytest
from ashley import services
from ashley.channels.discord.guilds import Guilds, GuildsFailed, Named
from ashley.connections.connections import Connections
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar
from fastapi.testclient import TestClient
from oauth_home_support import ORIGIN, Home, as_, client as client, google as google, home as home

GUILD, OTHER, CHANNEL = 1_234_567_890_123_456_789, 1_234_567_890_123_456_790, 1_234_567_890_123_456_791


class FakeGuilds(Guilds):
    def __init__(self) -> None:
        self.down = False

    async def servers(self) -> list[Named]:
        if self.down:
            raise GuildsFailed("unreachable")
        return [Named(GUILD, "Home"), Named(OTHER, "Friends")]

    async def channels(self, guild_id: int) -> list[Named]:
        if self.down:
            raise GuildsFailed("unreachable")
        if guild_id != GUILD:
            raise GuildsFailed("not_found")
        return [Named(CHANNEL, "ashley")]


@pytest.fixture
def bot(client: TestClient) -> Generator[FakeGuilds]:
    fake = FakeGuilds()
    services.register(Guilds, fake)
    yield fake
    services.unregister(Guilds)


def connection(client: TestClient, home: Home, kind: str) -> int:
    async def make() -> int:
        return (await services.get(Connections).add(home.household, kind, "", "http://x.test", "token", home.alana)).id
    return client.portal.call(make) if client.portal else 0


def make_admin(url: str, person: int) -> None:
    scalar(url, "UPDATE people SET admin = true WHERE id = %s RETURNING id", (person,))


def device(url: str, household: int, extra: str = "", values: str = "", medium: str = "text") -> int:
    return int(scalar(url, f"INSERT INTO devices (household_id, name, place, audience, medium, kind, token_sha256{extra}) "
                           f"VALUES (%s, 'dev', 'hall', 'present', %s, 'chat', sha256(%s::bytea){values}) RETURNING id",
                      (household, medium, secrets.token_bytes(8))))


def count(url: str) -> int:
    return int(scalar(url, "SELECT count(*) FROM devices"))


def test_the_servers_the_bot_is_in_are_listed_for_an_admin_and_refused_to_a_member(
        client: TestClient, home: Home, db_url: str, bot: FakeGuilds) -> None:
    make_admin(db_url, home.alana)
    cid = connection(client, home, "discord")
    got = client.get(f"/api/connections/{cid}/discord/servers")
    assert got.status_code == 200, got.text
    assert got.json() == {"names": [{"discord_id": str(GUILD), "name": "Home"}, {"discord_id": str(OTHER), "name": "Friends"}]}
    as_(client, home.sam_token)
    refused = client.get(f"/api/connections/{cid}/discord/servers")
    assert (refused.status_code, refused.json()["code"]) == (403, "admin_only")


def test_a_bot_that_cannot_be_asked_is_503_and_not_an_empty_list(client: TestClient, home: Home, db_url: str,
                                                                  bot: FakeGuilds) -> None:
    make_admin(db_url, home.alana)
    cid = connection(client, home, "discord")
    bot.down = True
    for tail in ("servers", f"channels?server={GUILD}"):
        got = client.get(f"/api/connections/{cid}/discord/{tail}")
        assert (got.status_code, got.json()["code"]) == (503, "unavailable")


def test_a_servers_text_channels_are_listed_and_a_server_the_bot_is_not_in_is_404(
        client: TestClient, home: Home, db_url: str, bot: FakeGuilds) -> None:
    make_admin(db_url, home.alana)
    cid = connection(client, home, "discord")
    got = client.get(f"/api/connections/{cid}/discord/channels", params={"server": str(GUILD)})
    assert got.json() == {"names": [{"discord_id": str(CHANNEL), "name": "ashley"}]}
    assert client.get(f"/api/connections/{cid}/discord/channels", params={"server": str(OTHER)}).status_code == 404
    assert client.get(f"/api/connections/{cid}/discord/channels").status_code == 422


def test_picking_a_server_and_channel_adds_the_server_device_once_and_reads_back(
        client: TestClient, home: Home, db_url: str, bot: FakeGuilds) -> None:
    make_admin(db_url, home.alana)
    cid = connection(client, home, "discord")
    assert client.get(f"/api/connections/{cid}/discord").json() == {"server_id": None, "home_channel_id": None}
    pick = {"server_id": str(GUILD), "home_channel_id": str(CHANNEL)}
    assert client.put(f"/api/connections/{cid}/discord", json=pick, headers=ORIGIN).status_code == 200
    assert client.put(f"/api/connections/{cid}/discord", json=pick, headers=ORIGIN).status_code == 200
    assert client.get(f"/api/connections/{cid}/discord").json() == pick
    assert count(db_url) == 1
    assert scalar(db_url, "SELECT discord_guild_id FROM devices LIMIT 1") == GUILD


def test_a_pick_the_bot_does_not_see_or_a_member_makes_changes_nothing(
        client: TestClient, home: Home, db_url: str, bot: FakeGuilds) -> None:
    make_admin(db_url, home.alana)
    cid = connection(client, home, "discord")
    unseen = client.put(f"/api/connections/{cid}/discord", headers=ORIGIN,
                        json={"server_id": str(GUILD), "home_channel_id": "99"})
    assert (unseen.status_code, unseen.json()["code"]) == (409, "refused")
    as_(client, home.sam_token)
    member = client.put(f"/api/connections/{cid}/discord", headers=ORIGIN,
                        json={"server_id": str(GUILD), "home_channel_id": str(CHANNEL)})
    assert (member.status_code, member.json()["code"]) == (403, "admin_only")
    assert count(db_url) == 0


def test_a_device_is_made_the_house_by_an_admin_and_a_satellite_cannot_be(
        client: TestClient, home: Home, db_url: str) -> None:
    make_admin(db_url, home.alana)
    cid = connection(client, home, "home_assistant")
    plain = device(db_url, home.household)
    satellite = device(db_url, home.household, ", esphome_host", ", 'kit.local'", "spoken")
    refused = client.put(f"/api/connections/{cid}/house-device", json={"device_id": satellite}, headers=ORIGIN)
    assert (refused.status_code, refused.json()["code"]) == (409, "refused")
    done = client.put(f"/api/connections/{cid}/house-device", json={"device_id": plain}, headers=ORIGIN)
    assert (done.status_code, done.json()) == (200, {"device_id": plain})
    forms = {d["id"]: d["form"] for d in client.get("/api/devices").json()["devices"]}
    assert forms[plain] == "house"
    as_(client, home.sam_token)
    member = client.put(f"/api/connections/{cid}/house-device", json={"device_id": plain}, headers=ORIGIN)
    assert (member.status_code, member.json()["code"]) == (403, "admin_only")


def test_another_kind_of_connection_has_none_of_these_routes(client: TestClient, home: Home, db_url: str,
                                                              bot: FakeGuilds) -> None:
    make_admin(db_url, home.alana)
    ha = connection(client, home, "home_assistant")
    assert client.get(f"/api/connections/{ha}/discord/servers").status_code == 404
    assert client.put(f"/api/connections/{ha}/house-device", json={"device_id": 1}, headers=ORIGIN).status_code == 404
    discord = connection(client, home, "discord")
    assert client.put(f"/api/connections/{discord}/house-device", json={"device_id": 1}, headers=ORIGIN).status_code == 404
