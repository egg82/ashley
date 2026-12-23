"""`GET /api/kiosk/board` through the real app and a real database: the household's shared rows alone, as each was written
by a turn, newest first and bounded; a private turn's action, a money action and another household's are never there; a
revoked device is 401 and an unreadable record 503, never an empty board."""

import base64
import hashlib
import os
import secrets
from collections.abc import Generator
from dataclasses import dataclass, replace
from datetime import UTC, datetime

import pytest
from ashley import services
from ashley.api.kiosk_board_models import KioskBoard
from ashley.api.kiosk_device import KIOSK_COOKIE
from ashley.channels import standing
from ashley.channels.devices import Devices
from ashley.channels.model import Audience, Inbound
from ashley.connections.connections import Connections
from ashley.live.live import load as live_config
from ashley.main import create_app
from ashley.people import admin
from ashley.senses.outside_record import OutsideRecord
from ashley.settings import Settings
from ashley.tools.outside import Outside
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar
from fastapi.testclient import TestClient
from outside_ask.test_outside_household import LAMP, Through
from outside_ask_support import CONVERSATION, TURN, asked, spec
import psycopg

PUBLIC = "https://ashley.test"
KEY = base64.b64encode(os.urandom(32)).decode()


@dataclass(frozen=True)
class Tablet:
    client: TestClient
    url: str
    home: int
    alana: int
    device: int

    def connect(self, kind: str, household: int | None = None) -> int:
        async def add() -> int:
            made = await services.get(Connections).add(household or self.home, kind, "", "https://thing.example", "s",
                                                       self.alana, "household")
            return made.id

        assert self.client.portal is not None
        return self.client.portal.call(add)

    def did(self, via: int, label: str, audience: Audience = "present") -> None:
        """A change nobody asked for, run through the real record as a turn said to `audience` makes it."""
        async def run() -> None:
            found = standing.of(Inbound(household_id=self.home, thread="device:3", text="x", kind="chat", medium="text",
                                        audience=audience, speaker_id=self.alana, shared=False, place=None,
                                        channel="device", unprompted=True, author="household"))
            assert found is not None
            source = Through((replace(spec("lamp", tier="runs"), label=label),), via=via)
            outside = Outside(source, found, (CONVERSATION, TURN), unasked=True)
            await outside.catalogue()
            assert not (await outside.call(asked("lamp", "a"))).is_error

        assert self.client.portal is not None
        self.client.portal.call(run)

    def board(self) -> list[str]:
        got = self.client.get("/api/kiosk/board")
        assert got.status_code == 200, got.text
        return [r.summary for r in KioskBoard.model_validate(got.json()).lately]


@pytest.fixture
def tablet(db_url: str) -> Generator[Tablet]:
    with psycopg.connect(db_url) as conn:
        home = admin.add_household(conn, "home", "UTC")
        alana = admin.add_person(conn, home, "Alana")
    token = secrets.token_urlsafe(16)
    device = int(scalar(db_url, "INSERT INTO devices (household_id, name, place, audience, medium, kind, token_sha256) "
                        "VALUES (%s, 'tablet', 'hallway', 'present', 'text', 'chat', %s) RETURNING id",
                        (home, hashlib.sha256(token.encode()).digest())))
    app = create_app(Settings(database_url=db_url, build_version="t", public_url=PUBLIC, connections_key=KEY))
    with TestClient(app, base_url=PUBLIC) as client:
        client.cookies.set(KIOSK_COOKIE, token)
        yield Tablet(client, db_url, home, alana, device)


def test_the_board_holds_the_households_shared_rows_alone_newest_first(tablet: Tablet) -> None:
    house, money = tablet.connect("home_assistant"), tablet.connect("sure")
    assert tablet.board() == []
    tablet.did(house, "first")
    tablet.did(house, "private turn", "owner")
    tablet.did(money, "money")
    tablet.did(house, "second")
    assert tablet.board() == ["second", "first"]
    got = tablet.client.get("/api/kiosk/board").json()["lately"][0]
    assert set(got) == {"id", "summary", "at", "undone_how"} and got["undone_how"] is None
    assert datetime.fromisoformat(got["at"]) <= datetime.now(UTC)


def test_another_households_action_is_not_on_this_board(tablet: Tablet) -> None:
    tablet.did(tablet.connect("home_assistant"), LAMP)
    scalar(tablet.url, "WITH other AS (INSERT INTO households (name, timezone) VALUES ('other', 'UTC') RETURNING id) "
           "UPDATE outside_actions SET household_id = other.id FROM other RETURNING outside_actions.id", ())
    assert tablet.board() == []


def test_the_board_is_bounded(tablet: Tablet) -> None:
    house = tablet.connect("home_assistant")
    for number in range(live_config().board_rows + 2):
        tablet.did(house, f"row {number}")
    assert len(tablet.board()) == live_config().board_rows


def test_a_revoked_device_is_401(tablet: Tablet) -> None:
    tablet.did(tablet.connect("home_assistant"), LAMP)
    assert tablet.board() == [LAMP]
    assert tablet.client.portal is not None
    assert tablet.client.portal.call(lambda: services.get(Devices).revoke(tablet.device))
    got = tablet.client.get("/api/kiosk/board")
    assert got.status_code == 401 and got.json()["code"] == "unauthorized"


def test_an_unreadable_record_is_503_and_not_an_empty_board(tablet: Tablet) -> None:
    services.unregister(OutsideRecord)
    got = tablet.client.get("/api/kiosk/board")
    assert got.status_code == 503 and got.json()["code"] == "unavailable"
