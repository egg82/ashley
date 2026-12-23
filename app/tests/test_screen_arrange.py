"""Arranging a device's screen at the screen itself, through the app on a real database: a move made there is nobody
signed in and not hers either, so a piece it pins keeps still for her and not for the screen; and a signed-in member
unpins from the Devices room."""

import asyncio
from collections.abc import Generator
from typing import Any

import pytest
from ashley.channels.device_rate import Rate
from ashley.channels.devices import Devices
from ashley.channels.postgres_devices import PostgresDevices
from ashley.db.database import Database
from ashley.db.pool import PoolDatabase
from ashley.workshop.commands import Move, ScreenCommand, Undo
from ashley.workshop.model import AT_SCREEN, HER, By, Place
from ashley.workshop.workshop import Applied, ScreenView, Workshop
from ashley import services
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, run
from screen_blind.sb_rig import ORIGIN, Rig, rig
from screen_blind.sb_support import CLOCK, CONVERSATION, add_device, build_workshop, env, replayed

MOVES = "/api/kiosk/layout/moves"


@pytest.fixture
def app(db_url: str) -> Generator[Rig]:
    with rig(db_url) as made:
        yield made


def move(app: Rig, token: str | None, piece: int, order: int, pinned: bool | None = None,
         headers: dict[str, str] | None = None) -> Any:
    cookies = {} if token is None else {"cookie": f"__Host-ashley_kiosk={token}"}
    body = {"piece_id": piece, "order": order, "size": "small", **({} if pinned is None else {"pinned": pinned})}
    return app.client.post(MOVES, json=body, headers={**(ORIGIN if headers is None else headers), **cookies})


def layout(app: Rig, token: str) -> dict[int, tuple[int, bool, bool]]:
    got = app.kiosk("/api/kiosk/layout", token).json()
    return {p["id"]: (p["order"], p["pinned"], p["pinned_here"]) for p in got["placed"]}


def by_her(app: Rig, device: int, command: ScreenCommand) -> Applied:
    return app.on_loop(lambda: services.get(Workshop).apply_screen(app.people.home, device, command))


def view(app: Rig, device: int) -> ScreenView:
    return app.on_loop(lambda: services.get(Workshop).screen(app.people.home, device))


def test_a_piece_pinned_at_the_screen_keeps_still_for_her_and_moves_for_the_screen(app: Rig) -> None:
    device, token = app.tablet()
    app.as_(None)
    got = move(app, token, CLOCK, 2, pinned=True)
    assert got.status_code == 200, got.text
    assert layout(app, token)[CLOCK] == (2, True, True)
    assert view(app, device).last_changed_by[CLOCK] == "person"
    assert by_her(app, device, Move(HER, CLOCK, Place(0, "small"))).outcome == "held"
    assert move(app, token, CLOCK, 1).status_code == 200
    assert layout(app, token)[CLOCK] == (1, True, True)
    released = move(app, token, CLOCK, 1, pinned=False)
    assert released.status_code == 200 and layout(app, token)[CLOCK] == (1, False, False)
    seq = released.json()["seq"]
    assert by_her(app, device, Undo(HER, seq)).outcome == "held"
    assert by_her(app, device, Move(HER, CLOCK, Place(0, "small"))).outcome == "accepted"
    pieces, outcomes = replayed(app.url, device)
    assert pieces == view(app, device).pieces and outcomes.count("held") == 2


def test_a_pin_a_signed_in_person_made_is_not_pinned_here(app: Rig) -> None:
    device, token = app.tablet()
    assert by_her(app, device, Move(By(app.people.alana), CLOCK, Place(0, "small"), held=True)).outcome == "accepted"
    assert layout(app, token)[CLOCK] == (0, True, False)


def test_the_conversation_is_pinned_like_the_rest_and_a_pinned_spot_is_refused_as_409(app: Rig) -> None:
    _, token = app.tablet()
    assert move(app, token, CONVERSATION, 3, pinned=True).status_code == 200
    taken = move(app, token, CLOCK, 3, pinned=True)
    assert taken.status_code == 409 and taken.json()["reason"] == "bad_place"
    assert layout(app, token)[CONVERSATION] == (3, True, True) and layout(app, token)[CLOCK][1] is False


def test_only_the_paired_screen_from_this_site_moves_and_each_move_is_counted(app: Rig) -> None:
    _, token = app.tablet()
    assert move(app, None, CLOCK, 1).status_code == 401
    assert move(app, token, CLOCK, 1, headers={"origin": "https://evil.test"}).status_code == 403
    app.as_("alana")
    assert move(app, None, CLOCK, 1).status_code == 401
    assert layout(app, token)[CLOCK] == (0, False, False)
    # Two an hour, not the shipped 60 a minute: a slow run crosses into the next minute and is never refused.
    services.register(Devices, PostgresDevices(services.get(Database), Rate(window_seconds=3600, max_requests=2)))
    assert [move(app, token, CLOCK, 0).status_code for _ in range(3)] == [200, 200, 429]


def test_a_member_sees_the_pins_and_unpins_and_another_household_sees_no_device(app: Rig) -> None:
    device, token = app.tablet()
    move(app, token, CLOCK, 2, pinned=True)
    path = f"/api/devices/{device}/pins"
    app.as_("kim")
    assert app.client.get(path).status_code == 404
    assert app.client.delete(f"{path}/{CLOCK}", headers=ORIGIN).status_code == 404
    app.as_(None)
    assert app.client.get(path).status_code == 401
    app.as_("sam")
    assert app.client.get(path).json() == {"pins": [{"piece_id": CLOCK, "label": "Clock", "pinned_here": True}]}
    assert app.client.delete(f"{path}/{CLOCK}", headers={"origin": "https://evil.test"}).status_code == 403
    assert app.client.delete(f"{path}/99", headers=ORIGIN).status_code == 404
    got = app.client.delete(f"{path}/{CLOCK}", headers=ORIGIN)
    assert got.status_code == 200 and got.json() == {"pins": []}
    assert layout(app, token)[CLOCK] == (2, False, False)


def test_her_move_and_a_pin_at_the_screen_at_once_are_decided_one_after_the_other(db_url: str) -> None:
    async def scenario() -> None:
        async with env(db_url) as e:
            site_b = PoolDatabase(db_url)
            await site_b.open()
            other = build_workshop(site_b)
            try:
                for n in range(12):
                    device = add_device(db_url, e.world.home, f"racer{n}", f"room{n}")
                    await e.workshop.apply_screen(e.world.home, device, Move(AT_SCREEN, CLOCK, Place(0, "small")))
                    pin, hers = await asyncio.gather(
                        e.workshop.apply_screen(e.world.home, device, Move(AT_SCREEN, CLOCK, Place(0, "small"), held=True)),
                        other.apply_screen(e.world.home, device, Move(HER, CLOCK, Place(2, "small"))))
                    assert pin.outcome == "accepted"
                    assert hers.outcome == ("held" if pin.seq < hers.seq else "accepted"), (pin, hers)
                    seen = await e.workshop.screen(e.world.home, device)
                    clock = next(p for p in seen.pieces if p.id == CLOCK)
                    assert clock.place.held and clock.place.order == 0 and CLOCK in seen.pinned_here
                    assert replayed(db_url, device)[0] == seen.pieces
            finally:
                await site_b.close()

    run(scenario(), 60.0)
