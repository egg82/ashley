"""Every device-change route is scoped to the caller's household and to unrevoked devices: another household's device
and a revoked one are 404, for an admin too, and the row stays as it was."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from dw_support import ORIGIN, World, as_, client as client, device, revoke_in_db, row, text_screen, world as world
from dw_support import db_url as db_url, migrated_template as migrated_template

Call = Callable[[TestClient, int], Response]
ROUTES: dict[str, tuple[Call, Callable[[str, int], int]]] = {
    "revoke": (lambda c, i: c.delete(f"/api/devices/{i}", headers=ORIGIN), lambda u, h: device(u, h)),
    "read-satellite": (lambda c, i: c.get(f"/api/devices/{i}/satellite"), lambda u, h: device(u, h)),
    "put-satellite": (lambda c, i: c.put(f"/api/devices/{i}/satellite", json={"host": "h.local"}, headers=ORIGIN),
                      lambda u, h: device(u, h)),
    "takes-controls": (lambda c, i: c.put(f"/api/devices/{i}/takes-controls", json={"takes": True}, headers=ORIGIN),
                       lambda u, h: text_screen(u, h)),
}


@pytest.mark.parametrize("route", ROUTES)
def test_a_device_of_another_household_is_404_even_for_an_admin(client: TestClient, world: World, route: str) -> None:
    call, make = ROUTES[route]
    as_(client, world.admin_token)
    mine = make(world.url, world.home)
    assert call(client, mine).status_code in (200, 204)
    theirs = make(world.url, world.other)
    before = row(world.url, theirs)
    got = call(client, theirs)
    assert got.status_code == 404 and got.json()["code"] == "not_found"
    assert row(world.url, theirs) == before


@pytest.mark.parametrize("route", ROUTES)
def test_a_revoked_device_is_404(client: TestClient, world: World, route: str) -> None:
    call, make = ROUTES[route]
    as_(client, world.admin_token)
    live = make(world.url, world.home)
    assert call(client, live).status_code in (200, 204)
    gone = make(world.url, world.home)
    revoke_in_db(world.url, gone)
    before = row(world.url, gone)
    got = call(client, gone)
    assert got.status_code == 404 and got.json()["code"] == "not_found"
    assert row(world.url, gone) == before


def test_a_device_that_never_existed_is_404(client: TestClient, world: World) -> None:
    as_(client, world.admin_token)
    assert client.delete("/api/devices/999999", headers=ORIGIN).status_code == 404


def test_another_households_admin_cannot_revoke_and_the_device_stays_revocable_by_its_own(client: TestClient, world: World) -> None:
    dev = device(world.url, world.home)
    as_(client, world.other_admin_token)
    assert client.delete(f"/api/devices/{dev}", headers=ORIGIN).status_code == 404
    as_(client, world.admin_token)
    assert client.delete(f"/api/devices/{dev}", headers=ORIGIN).status_code == 204
