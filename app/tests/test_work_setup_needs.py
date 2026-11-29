"""`GET /api/work` raises a waiting-on-a-person item for each sign-in waiting to be let in and for each voice satellite with
no host, to admins only; each carries its kind and a `target_id` and clears when the person acts or the target goes away."""

import logging
from typing import Any

import psycopg
import pytest
from dw_support import device
from hp_support import (World, db_url as db_url, migrated_template as migrated_template, put_json,
                        world as world)

STRANGER = "zq-sub-stranger-0001"
NAME = "zqKestrelName"


def entries(client: Any) -> list[dict[str, Any]]:
    got = client.get("/api/work")
    assert got.status_code == 200, got.text
    return list(got.json()["entries"])


def of_kind(client: Any, kind: str) -> list[dict[str, Any]]:
    return [e for e in entries(client) if e["kind"] == kind]


def hostless(w: World) -> int:
    return device(w.home.url, w.home.first)


def test_a_waiting_signin_is_a_row_for_an_admin_and_clears_when_mapped_or_dismissed(world: World) -> None:
    sid = world.stranger(STRANGER, NAME)
    rows = of_kind(world.as_admin(), "signin_waiting")
    assert [(r["target_id"], r["lane"], r["state"]) for r in rows] == [(sid, "waiting", "waiting_on_you")]
    assert NAME in rows[0]["title"]
    assert put_json(world.as_admin(), f"/api/signins/waiting/{sid}/dismissed", {"dismissed": True}).status_code == 204
    assert of_kind(world.as_admin(), "signin_waiting") == []
    assert put_json(world.as_admin(), f"/api/signins/waiting/{sid}/dismissed", {"dismissed": False}).status_code == 204
    assert len(of_kind(world.as_admin(), "signin_waiting")) == 1
    mapped = world.as_admin().post(f"/api/signins/waiting/{sid}/map", json={"name": "Eve"}, headers={"origin": "https://ashley.test"})
    assert mapped.status_code == 200, mapped.text
    assert of_kind(world.as_admin(), "signin_waiting") == []


def test_a_member_sees_no_setup_rows(world: World) -> None:
    world.stranger(STRANGER, NAME)
    hostless(world)
    assert [e for e in entries(world.as_member()) if e["kind"] in ("signin_waiting", "satellite_host")] == []
    assert len(of_kind(world.as_admin(), "satellite_host")) == 1


def test_a_spoken_device_with_no_host_is_a_row_that_clears_when_it_has_a_host_or_is_revoked(world: World) -> None:
    mine = hostless(world)
    second = hostless(world)
    device(world.home.url, world.home.first, medium="text")
    device(world.home.url, world.home.other, medium="spoken")
    rows = of_kind(world.as_admin(), "satellite_host")
    assert sorted((r["id"], r["target_id"], r["lane"], r["state"]) for r in rows) == sorted(
        [(mine, str(mine), "waiting", "waiting_on_you"), (second, str(second), "waiting", "waiting_on_you")])
    put = put_json(world.as_admin(), f"/api/devices/{mine}/satellite", {"host": "kitchen.local"})
    assert put.status_code == 200, put.text
    assert [r["id"] for r in of_kind(world.as_admin(), "satellite_host")] == [second]
    with psycopg.connect(world.home.url) as conn:
        conn.execute("UPDATE devices SET revoked_at = now() WHERE id = %s", (second,))
    assert of_kind(world.as_admin(), "satellite_host") == []


def test_a_discord_server_or_the_house_is_not_a_satellite_with_no_host(world: World) -> None:
    device(world.home.url, world.home.first, extra=", discord_guild_id, discord_home_channel_id", values=", 1, 2")
    device(world.home.url, world.home.first, extra=", house", values=", true")
    mine = hostless(world)
    assert [r["id"] for r in of_kind(world.as_admin(), "satellite_host")] == [mine]


def test_listing_logs_no_name(world: World, caplog: pytest.LogCaptureFixture) -> None:
    world.stranger(STRANGER, NAME)
    hostless(world)
    with caplog.at_level(logging.INFO):
        assert of_kind(world.as_admin(), "signin_waiting")
    assert NAME not in caplog.text


def lane(client: Any) -> int:
    return len([e for e in entries(client) if e["lane"] == "waiting"])


def pill(client: Any) -> int | None:
    got = client.get("/api/house/glance")
    assert got.status_code == 200, got.text
    return got.json()["needs_attention"]["waiting_on_you"]


def test_the_house_count_is_the_length_of_the_waiting_lane_for_an_admin_and_for_a_member(world: World) -> None:
    world.stranger(STRANGER, NAME)
    hostless(world)
    assert lane(world.as_admin()) == 2
    assert pill(world.as_admin()) == 2
    assert lane(world.as_member()) == 0
    assert pill(world.as_member()) == 0
