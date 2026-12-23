"""A camera piece through the real app, over the camera port's Home Assistant double: the body is a reference to a camera
and nothing else; its person reads a live feed or a still of it, asked of the household's list on every read and again
while a feed is open; one taken off the list, gone from the connection or another connection's is `gone`, a service that
does not answer `unreachable`; another person's project never reaches a camera; no frame or name is logged; she can name
one from her `cameras` tool, and `bench_look` draws none; a person puts one into a chat only while it may be shown."""

import asyncio
import base64
import json
import logging
import time
from collections.abc import Generator
from dataclasses import dataclass, replace
from uuid import uuid4

import pytest
from ashley import services
from ashley.api import camera_piece
from ashley.api.camera_piece_models import CameraShown, HouseCameras
from ashley.api.person import person_signed_in
from ashley.api.screen_feed_models import FeedSignal
from ashley.cameras.cameras import Cameras
from ashley.cameras.model import LiveAnswer, LiveSession
from ashley.cameras.routed import RoutedCameras
from ashley.connections.connections import Connections
from ashley.connections.settings_read import SettingsReader
from ashley.home_assistant.cameras import NAME, HaCameras
from ashley.home_assistant.homes import Homes
from ashley.home_assistant.house import Snapshot
from ashley.inference.model import ToolCall
from ashley.main import create_app
from ashley.people.model import Person
from ashley.settings import Settings
from ashley.signin.model import SignedIn
from ashley.tools.bench_look import BenchLookTools
from ashley.workshop import rules
from ashley.workshop.commands import Add
from ashley.workshop.decide import EMPTY, Accepted, decide
from ashley.workshop.model import HER, Owner, Piece, Place, Text
from ashley.workshop.workshop import BenchNotFound, BenchView, Workshop
from bench_tools_support import FakeWorkshop
from fastapi.testclient import TestClient
from homes_support import AnyHousehold
from house_double_support import MemoryHouse, state
from money_support import HeldConnections
from respond_support import ALANA, HOME, SAM
from test_camera_port import BACK, HALL, PORCH, STILL, Settings as ListedCameras

PUBLIC = "https://ashley.test"
OFFER = "v=0\r\no=- 7 7 IN IP4 192.0.2.50\r\nzqOFFERBODY"
ANSWER = "v=0\r\no=- 8 8 IN IP4 192.0.2.51\r\nzqANSWERBODY"
BENCH, PIECE = 4, 9
URL = f"/api/benches/{BENCH}/pieces/{PIECE}/camera"


@dataclass
class OwnedWorkshop(FakeWorkshop):
    """ALANA's bench: anyone else's read is the workshop's own not-found."""

    async def read(self, owner: Owner, bench_id: int) -> BenchView:
        if owner.person_id != ALANA.id:
            raise BenchNotFound(bench_id)
        return await super().read(owner, bench_id)


@dataclass
class World:
    house: MemoryHouse
    workshop: OwnedWorkshop
    connections: HeldConnections
    connection: int


def body_of(connection: int, camera: str) -> str:
    return json.dumps({"connection": connection, "camera": camera})


def holding(camera: str, connection: int) -> tuple[Piece, ...]:
    return (Piece(PIECE, "camera", Text("Print", body_of(connection, camera)), 1, Place(0, "medium"), PIECE),)


CURRENT: list[World] = []


def wire() -> None:
    w = CURRENT[0]
    services.register(Connections, w.connections)
    services.register(Homes, AnyHousehold(w.house))
    services.register(Cameras, RoutedCameras({NAME: HaCameras()}, 3))
    services.register(Workshop, w.workshop)


@pytest.fixture
def world() -> Generator[World]:
    house = MemoryHouse()
    house.things = [state(PORCH, "Porch", "idle"), state(HALL, "Hall", "idle"), state(BACK, "Back garden", "idle")]
    house.stills = {PORCH: Snapshot(STILL, "image/png"), HALL: None, BACK: Snapshot(STILL, "image/png")}
    house.live_script = [LiveSession("zqsession01"), LiveAnswer(ANSWER)]
    held = HeldConnections()
    held.connect(HOME.id, "http://ha.test", "k", NAME)
    connection = next(iter(held.held.values())).connection.id
    services.register(SettingsReader, ListedCameras())
    CURRENT[:] = [World(house, OwnedWorkshop(pieces=holding(PORCH, connection)), held, connection)]
    wire()
    yield CURRENT[0]
    for interface in (Connections, Homes, Cameras, SettingsReader, Workshop):
        services.unregister(interface)


def client(who: Person = ALANA) -> TestClient:
    app = create_app(Settings(database_url="", build_version="test", public_url=PUBLIC))
    app.dependency_overrides[person_signed_in] = lambda: SignedIn(1, who)
    wire()
    return TestClient(app, base_url=PUBLIC, headers={"origin": PUBLIC})


def shown(c: TestClient) -> CameraShown:
    got = c.get(URL)
    assert got.status_code == 200, got.text
    assert got.headers["cache-control"] == "no-store"
    return CameraShown.model_validate(got.json())


def test_the_body_is_a_reference_and_nothing_else() -> None:
    def add(body: str) -> str:
        got = decide(EMPTY, Add(HER, "camera", Text("Print", body), "medium"), rules.load())
        return "accepted" if isinstance(got, Accepted) else got.reason

    assert add(body_of(3, PORCH)) == "accepted" and add("") == "accepted"
    for bad in ("http://cam.test/x", body_of(3, "http://cam.test/x"), json.dumps({"connection": 3}),
                json.dumps({"connection": "3", "camera": PORCH}), json.dumps({"connection": True, "camera": PORCH}),
                json.dumps({"connection": 3, "camera": PORCH, "token": "zq"})):
        assert add(bad) == "bad_camera", bad


def test_a_camera_with_live_video_is_offered_as_a_feed_and_one_without_as_a_still(world: World) -> None:
    got = shown(client())
    assert (got.state, got.title, got.picture) == ("live", "Porch", None)
    world.house.no_live = frozenset({PORCH})
    got = shown(client())
    assert got.state == "still" and got.picture == "data:image/png;base64," + base64.b64encode(STILL).decode()
    world.workshop.pieces = holding(HALL, world.connection)
    world.house.no_live = frozenset({HALL})
    assert shown(client()).state == "no_picture"


def test_who_may_see_it_is_asked_on_every_read(world: World) -> None:
    c = client()
    assert shown(c).state == "live"
    services.register(SettingsReader, ListedCameras((HALL,)))
    assert (shown(c).state, shown(c).title) == ("gone", None)
    refused = c.post(URL + "/offer", json={"offer": OFFER})
    assert refused.status_code == 404 and world.house.offers == []


def test_gone_another_connections_and_unreachable_are_told_apart(world: World) -> None:
    world.house.things = [state(HALL, "Hall", "idle")]
    assert shown(client()).state == "gone"
    world.house.things = [state(PORCH, "Porch", "idle")]
    world.workshop.pieces = holding(PORCH, world.connection + 100)
    assert shown(client()).state == "gone"
    world.workshop.pieces = holding(PORCH, world.connection)
    world.house.down = True
    assert shown(client()).state == "unreachable"


def test_another_persons_project_never_reaches_the_camera(world: World) -> None:
    c = client(SAM)
    assert c.get(URL).status_code == 404
    assert c.post(URL + "/offer", json={"offer": OFFER}).status_code == 404
    assert c.post(URL + "/candidate", json={"session_id": "s", "candidate": "c"}).status_code == 404
    assert world.house.offers == [] and world.house.candidates == []


def signals(c: TestClient, enough: int) -> list[object]:
    got: list[object] = []
    with c.stream("POST", URL + "/offer", json={"offer": OFFER}) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.startswith("data: "):
                got.append(FeedSignal.model_validate_json(line.removeprefix("data: ")).root.model_dump())
                if len(got) == enough:
                    break
    return got


def test_the_offer_is_relayed_and_the_feed_ends_when_the_camera_may_no_longer_be_shown(
        world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(camera_piece, "CONFIG", replace(camera_piece.CONFIG, piece_check_s=0.05, stream_s=3))
    c = client()
    assert signals(c, 2)[1] == {"type": "answer", "answer": ANSWER}
    assert world.house.offers == [(PORCH, OFFER)]
    listed = ListedCameras()
    services.register(SettingsReader, listed)
    started = time.monotonic()
    got: list[object] = []
    with c.stream("POST", URL + "/offer", json={"offer": OFFER}) as response:
        for line in response.iter_lines():
            if line.startswith("data: "):
                got.append(FeedSignal.model_validate_json(line.removeprefix("data: ")).root.model_dump())
                listed.looks = (HALL,)
    assert got[-1] == {"type": "error", "code": "unavailable"} and time.monotonic() - started < 2


def test_no_frame_offer_or_camera_is_logged(world: World, caplog: pytest.LogCaptureFixture) -> None:
    world.house.no_live = frozenset({PORCH})
    with caplog.at_level(logging.INFO):
        assert shown(client()).state == "still"
    out = caplog.text
    assert "camera.piece" in out
    assert "zq_porch" not in out and "Porch" not in out and base64.b64encode(STILL).decode()[:24] not in out


def test_a_person_names_the_cameras_that_may_be_put_on_a_project(world: World) -> None:
    got = HouseCameras.model_validate(client().get("/api/cameras").json())
    assert [(x.connection, x.camera, x.title) for x in got.cameras] == [
        (world.connection, PORCH, "Porch"), (world.connection, HALL, "Hall")]
    assert got.unread is False


def test_bench_look_draws_no_camera_and_names_the_one_to_look_through(world: World) -> None:
    tools = BenchLookTools(HOME.id, ALANA.id, BENCH, 1, 1)
    got = asyncio.run(tools.call(ToolCall(str(uuid4()), "bench_look", {"piece_id": PIECE})))
    assert got.is_error and f'camera_look, camera "{PORCH}"' in got.content and not got.images
