"""Blind contract tests of the Discord pickers: what the bot sees is listed in Discord's order and 503 when Discord cannot
be asked (never an empty 200); a server and home channel the bot sees are stored on the household's one server device
(added when it has none, never a second), and a pair it does not see, or a server another device already is, is refused
and stores nothing."""

import pytest
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from ashley.channels.discord.guilds import Reason
from cp_support import (NAMES, ORIGIN, ROOM_A1, ROOM_A2, ROOM_B1, SERVER_A, SERVER_B, World, device, device_count,
                        discord_servers, forms, pick, snapshot)
from cp_support import client as client, guilds as guilds
from fastapi.testclient import TestClient

REASONS: list[Reason] = ["no_token", "refused", "unreachable", "unexpected"]


def _put(c: TestClient, w: World, server: int, channel: int) -> int:
    return c.put(f"/api/connections/{w.discord}/discord", json=pick(server, channel), headers=ORIGIN).status_code


def test_the_servers_and_a_servers_channels_are_listed_in_discords_order_with_string_ids(
        client: tuple[TestClient, World]) -> None:
    c, w = client
    servers = c.get(f"/api/connections/{w.discord}/discord/servers")
    assert servers.status_code == 200
    assert servers.json() == {"names": [{"discord_id": str(SERVER_A), "name": NAMES[0]},
                                        {"discord_id": str(SERVER_B), "name": NAMES[1]}]}
    channels = c.get(f"/api/connections/{w.discord}/discord/channels", params={"server": str(SERVER_A)})
    assert channels.json() == {"names": [{"discord_id": str(ROOM_A1), "name": NAMES[2]},
                                         {"discord_id": str(ROOM_A2), "name": NAMES[3]}]}
    w.guilds.names = {SERVER_B: NAMES[1], SERVER_A: NAMES[0]}
    again = c.get(f"/api/connections/{w.discord}/discord/servers").json()["names"]
    assert [n["discord_id"] for n in again] == [str(SERVER_B), str(SERVER_A)]


def test_a_server_the_bot_is_not_in_has_no_channels(client: tuple[TestClient, World]) -> None:
    c, w = client
    assert c.get(f"/api/connections/{w.discord}/discord/channels", params={"server": str(SERVER_B)}).status_code == 200
    gone = c.get(f"/api/connections/{w.discord}/discord/channels", params={"server": "333"})
    assert gone.status_code == 404 and gone.json()["code"] == "not_found"


@pytest.mark.parametrize("server", ["", "0", "abc", "-1", "9223372036854775808", "12345678901234567890"])
def test_a_server_that_is_not_a_snowflake_is_a_validation_error(client: tuple[TestClient, World], server: str) -> None:
    c, w = client
    assert c.get(f"/api/connections/{w.discord}/discord/channels", params={"server": str(SERVER_A)}).status_code == 200
    assert c.get(f"/api/connections/{w.discord}/discord/channels", params={"server": server}).status_code == 422
    assert c.get(f"/api/connections/{w.discord}/discord/channels").status_code == 422


@pytest.mark.parametrize("reason", REASONS)
def test_when_discord_cannot_be_asked_the_reads_are_503_never_an_empty_list(client: tuple[TestClient, World],
                                                                            reason: Reason) -> None:
    c, w = client
    assert c.get(f"/api/connections/{w.discord}/discord/servers").json()["names"]
    w.guilds.down = reason
    for got in (c.get(f"/api/connections/{w.discord}/discord/servers"),
                c.get(f"/api/connections/{w.discord}/discord/channels", params={"server": str(SERVER_A)})):
        assert got.status_code == 503 and got.json()["code"] == "unavailable"
        assert not any(name in got.text for name in NAMES)


@pytest.mark.parametrize("reason", REASONS)
def test_a_write_when_discord_cannot_be_asked_is_503_and_stores_nothing(client: tuple[TestClient, World],
                                                                        reason: Reason) -> None:
    c, w = client
    before = snapshot(w.url)
    w.guilds.down = reason
    got = c.put(f"/api/connections/{w.discord}/discord", json=pick(SERVER_A, ROOM_A1), headers=ORIGIN)
    assert got.status_code == 503 and got.json()["code"] == "unavailable"
    assert snapshot(w.url) == before and device_count(w.url, w.home) == 0
    w.guilds.down = None
    assert _put(c, w, SERVER_A, ROOM_A1) == 200


def test_nothing_is_chosen_until_a_pair_is_put_and_it_reads_back(client: tuple[TestClient, World]) -> None:
    c, w = client
    assert c.get(f"/api/connections/{w.discord}/discord").json() == {"server_id": None, "home_channel_id": None}
    put = c.put(f"/api/connections/{w.discord}/discord", json=pick(SERVER_A, ROOM_A2), headers=ORIGIN)
    assert put.status_code == 200 and put.json() == pick(SERVER_A, ROOM_A2)
    assert c.get(f"/api/connections/{w.discord}/discord").json() == pick(SERVER_A, ROOM_A2)
    (stored,) = discord_servers(w.url)
    assert (stored.device.household_id, stored.guild_id, stored.home_channel_id) == (w.home, SERVER_A, ROOM_A2)


def test_the_household_gets_one_server_device_and_a_second_pick_changes_it_rather_than_adding_one(
        client: tuple[TestClient, World]) -> None:
    c, w = client
    assert _put(c, w, SERVER_A, ROOM_A1) == 200
    (first,) = discord_servers(w.url)
    assert device_count(w.url, w.home) == 1
    assert _put(c, w, SERVER_A, ROOM_A2) == 200 and _put(c, w, SERVER_A, ROOM_A2) == 200
    assert _put(c, w, SERVER_B, ROOM_B1) == 200
    (last,) = discord_servers(w.url)
    assert last.device.id == first.device.id and device_count(w.url, w.home) == 1
    assert (last.guild_id, last.home_channel_id) == (SERVER_B, ROOM_B1)
    assert c.get(f"/api/connections/{w.discord}/discord").json() == pick(SERVER_B, ROOM_B1)


def test_a_household_that_already_has_a_server_device_has_that_one_set_and_no_other_added(
        client: tuple[TestClient, World]) -> None:
    c, w = client
    other = device(w.url, w.home, "tablet")
    mine = device(w.url, w.home, "server", ", discord_guild_id, discord_home_channel_id", f", {SERVER_B}, {ROOM_B1}")
    assert c.get(f"/api/connections/{w.discord}/discord").json() == pick(SERVER_B, ROOM_B1)
    assert _put(c, w, SERVER_A, ROOM_A1) == 200
    (stored,) = discord_servers(w.url)
    assert stored.device.id == mine and (stored.guild_id, stored.home_channel_id) == (SERVER_A, ROOM_A1)
    assert device_count(w.url, w.home) == 2 and forms(w.url, w.home) == {other: "other", mine: "discord_server"}


@pytest.mark.parametrize(("server", "channel"), [
    (333, ROOM_A1), (SERVER_A, ROOM_B1), (SERVER_B, ROOM_A1), (SERVER_A, 999), (333, 999)])
def test_a_pair_the_bot_does_not_see_is_refused_and_nothing_is_stored(client: tuple[TestClient, World], server: int,
                                                                      channel: int) -> None:
    c, w = client
    assert _put(c, w, SERVER_A, ROOM_A1) == 200
    before = snapshot(w.url)
    refused = c.put(f"/api/connections/{w.discord}/discord", json=pick(server, channel), headers=ORIGIN)
    assert refused.status_code == 409 and refused.json()["code"] == "refused"
    assert snapshot(w.url) == before
    assert c.get(f"/api/connections/{w.discord}/discord").json() == pick(SERVER_A, ROOM_A1)


def test_a_refused_pair_on_a_household_with_no_server_device_adds_none(client: tuple[TestClient, World]) -> None:
    c, w = client
    assert c.put(f"/api/connections/{w.discord}/discord", json=pick(SERVER_A, ROOM_B1), headers=ORIGIN).status_code == 409
    assert device_count(w.url, w.home) == 0 and discord_servers(w.url) == []
    assert c.get(f"/api/connections/{w.discord}/discord").json() == {"server_id": None, "home_channel_id": None}


def test_a_server_another_device_already_is_is_refused_and_nothing_changes(client: tuple[TestClient, World]) -> None:
    c, w = client
    device(w.url, w.other, "kims", ", discord_guild_id, discord_home_channel_id", f", {SERVER_B}, {ROOM_B1}")
    assert _put(c, w, SERVER_A, ROOM_A1) == 200
    before = snapshot(w.url)
    refused = c.put(f"/api/connections/{w.discord}/discord", json=pick(SERVER_B, ROOM_B1), headers=ORIGIN)
    assert refused.status_code == 409 and refused.json()["code"] == "refused"
    assert snapshot(w.url) == before


@pytest.mark.parametrize("body", [
    {}, {"server_id": str(SERVER_A)}, {"home_channel_id": str(ROOM_A1)},
    {**pick(SERVER_A, ROOM_A1), "extra": "x"}, {"server_id": SERVER_A, "home_channel_id": ROOM_A1},
    {"server_id": "0", "home_channel_id": str(ROOM_A1)}, {"server_id": "abc", "home_channel_id": str(ROOM_A1)}])
def test_a_body_outside_its_schema_is_a_validation_error_and_stores_nothing(client: tuple[TestClient, World],
                                                                            body: dict[str, object]) -> None:
    c, w = client
    assert c.put(f"/api/connections/{w.discord}/discord", json=body, headers=ORIGIN).status_code == 422
    assert device_count(w.url, w.home) == 0
    assert _put(c, w, SERVER_A, ROOM_A1) == 200


@pytest.mark.xfail(strict=True, reason="put_discord adds the household's server device before set_discord_server refuses a "
                   "server another device holds, so a refused pick leaves a new unset 'Discord' device behind")
def test_a_refused_server_another_device_is_leaves_a_household_with_no_server_device_without_one(
        client: tuple[TestClient, World]) -> None:
    c, w = client
    device(w.url, w.other, "kims", ", discord_guild_id, discord_home_channel_id", f", {SERVER_B}, {ROOM_B1}")
    before = snapshot(w.url)
    refused = c.put(f"/api/connections/{w.discord}/discord", json=pick(SERVER_B, ROOM_B1), headers=ORIGIN)
    assert refused.status_code == 409
    assert snapshot(w.url) == before and device_count(w.url, w.home) == 0
