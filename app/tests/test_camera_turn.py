"""`camera_turn` over Home Assistant's adapter against a house whose camera really moves: each press shifts the picture the
proxy gives, as the last keyframe of a stream does. Directions are as seen in the picture; nothing moves for a refusal;
the picture returned is from after the move and at rest; and only a person's settings route says what turns a camera."""

import io
import logging
import random
from collections.abc import AsyncGenerator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass, field, replace
from typing import Any

import pytest
from PIL import Image as PilImage
from fastapi.testclient import TestClient
from files_support import sync
from ashley import services
from ashley.connections.model import Port
from ashley.connections.settings import SettingValue, SettingValues
from ashley.connections.settings_read import SettingsReader
from ashley.home_assistant.ha_pan_tilt import pan_tilts
from ashley.home_assistant.homes import Homes
from ashley.home_assistant.house import Axis, HouseRejected, PanTilt, Performed, Snapshot
from ashley.inference.model import ToolResult
from ashley.looks.looks import Looks
from ashley.tools import camera_turn
from ashley.tools.camera_specs import CAMERAS, TURN
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from homes_support import AnyHousehold
from house_double_support import MemoryHouse, state
from oauth_home_support import Home as People, client as client, google as google, home as home
from test_camera_port import NAME, PORCH, Settings, body, run, world
from test_connection_settings_routes import OneHouse, add, put, settings_url

MOTOR = "d0c1"
PAN = Axis("number.zq_pan_step", "button.zq_pan_right", "button.zq_pan_left")
TILT = Axis("number.zq_tilt_step", "button.zq_tilt_up", "button.zq_tilt_down")


def frame(position: tuple[int, int], count: int) -> Snapshot:
    """The room as seen from `position`: a fixed pattern that shifts with it, one corner pixel telling frames apart."""
    wall = random.Random(7)
    pattern = PilImage.new("L", (40, 40))
    pattern.putdata([wall.randrange(256) for _ in range(1600)])
    seen = pattern.crop((position[0], position[1], position[0] + 10, position[1] + 10)).resize((100, 100),
                                                                                           PilImage.Resampling.NEAREST)
    seen.putpixel((0, 0), count % 256)
    out = io.BytesIO()
    seen.save(out, "PNG")
    return Snapshot(out.getvalue(), "image/png")


@dataclass
class MovingHouse(MemoryHouse):
    """A camera at `position` in device terms, ten degrees a cell, stopping at `limit` cells each way. After a press the
    proxy repeats its last keyframe `stale` times, then shows each of `on_the_way` before the camera's own position. A
    `stuck` stream repeats it for ever."""

    position: tuple[int, int] = (10, 10)
    limit: int = 20
    step: dict[str, int] = field(default_factory=dict[str, int])
    stale: int = 0
    stuck: bool = False
    on_the_way: list[tuple[int, int]] = field(default_factory=list[tuple[int, int]])
    frames: int = 0
    refuses: str = ""
    _repeat: int = 0
    _last: Snapshot | None = None

    async def perform(self, action: str, ids: tuple[str, ...], data: Mapping[str, Any]) -> Performed:
        self._may()
        self.done.append(("perform", action, "", ids, dict(data)))
        if action == "number.set_value":
            self.step[ids[0]] = data["value"]
            return Performed()
        if ids[0] == self.refuses:
            raise HouseRejected("no")
        axis, sign = next((a, s) for a, pair in ((0, PAN), (1, TILT))
                          for s, button in ((1, pair.plus), (-1, pair.minus)) if button == ids[0])
        x, y = self.position
        moved = self.step[(PAN, TILT)[axis].step] // 10 * sign
        # The device's right is the pattern's right and its up the pattern's top.
        x, y = (x + moved, y) if axis == 0 else (x, y - moved)
        self.position = (min(max(x, 0), self.limit), min(max(y, 0), self.limit))
        self._repeat = self.stale
        return Performed()

    async def snapshot(self, camera: str) -> Snapshot | None:
        self._up()
        if self._last is not None and (self._repeat or (self.stuck and self.step and not self.on_the_way)):
            self._repeat = max(self._repeat - 1, 0)
            return self._last
        where = self.on_the_way.pop(0) if self.step and self.on_the_way else self.position
        self.frames += 1
        self._last = frame(where, self.frames)
        return self._last


class Turns(Settings):
    def __init__(self, turns: Mapping[str, str] | None = None, invert: tuple[str, ...] = ()) -> None:
        super().__init__()
        self.turns = {PORCH: MOTOR} if turns is None else dict(turns)
        self.invert = invert

    async def of(self, household_id: int, port: Port) -> SettingValues:
        values: dict[str, SettingValue] = {"look_cameras": list(self.looks),
                                           "camera_turns": {c: [d] for c, d in self.turns.items()}}
        for key in self.invert:
            values[key] = [PORCH]
        return values


@pytest.fixture(autouse=True)
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(camera_turn, "CONFIG", replace(camera_turn.CONFIG, settle_s=0.001, poll_s=0.001, deadline_s=0.2))


@asynccontextmanager
async def rig(url: str, settings: Turns | None = None) -> AsyncGenerator[tuple[MovingHouse, int, int, int]]:
    async with world(url) as (made, home_id, conversation, turn_id):
        house = MovingHouse(things=[*made.things, *(state(e, e, "unknown") for a in (PAN, TILT)
                                                    for e in (a.step, a.plus, a.minus))],
                            turning=[PanTilt(MOTOR, "Motor", PAN, TILT)])
        house.stills = made.stills
        services.register(Homes, AnyHousehold(house))
        services.register(SettingsReader, settings or Turns())
        yield house, home_id, conversation, turn_id


async def turned(home_id: int, conversation: int, turn_id: int, right: int, up: int, camera: str = PORCH) -> ToolResult:
    return await run(home_id, conversation, turn_id, TURN, {"camera": camera, "right": right, "up": up})


def presses(house: MemoryHouse) -> list[tuple[str, object]]:
    return [(ids[0], data.get("value")) for _, _, _, ids, data in house.done]


def shows(result: ToolResult, position: tuple[int, int]) -> bool:
    """Whether the picture returned is the room as seen from `position`."""
    (picture,) = result.images
    got = PilImage.open(io.BytesIO(picture.data)).convert("L").resize((10, 10))
    want = PilImage.open(io.BytesIO(frame(position, 0).data)).resize((10, 10))
    differing = [abs(a - b) > 24 for a, b in zip(got.tobytes(), want.tobytes(), strict=True)]
    return sum(differing) < 3


@sync
@pytest.mark.parametrize("invert, right, up, button, degrees", [
    ((), 30, 0, PAN.plus, 30), ((), -30, 0, PAN.minus, 30), ((), 0, 20, TILT.plus, 20), ((), 0, -20, TILT.minus, 20),
    (("camera_invert_pan",), 30, 0, PAN.minus, 30), (("camera_invert_pan",), 0, 20, TILT.plus, 20),
    (("camera_invert_tilt",), 0, 20, TILT.minus, 20), (("camera_invert_tilt",), -30, 0, PAN.minus, 30)])
async def test_a_direction_in_the_picture_presses_the_button_the_mounting_calls_for(
        db_url: str, invert: tuple[str, ...], right: int, up: int, button: str, degrees: int) -> None:
    async with rig(db_url, Turns(invert=invert)) as (house, home_id, conversation, turn_id):
        assert not (await turned(home_id, conversation, turn_id, right, up)).is_error
        assert presses(house)[1:] == [(button, None)] and presses(house)[0][1] == degrees


@sync
async def test_the_picture_after_the_move_is_returned_and_kept_as_a_look(db_url: str) -> None:
    async with rig(db_url) as (_, home_id, conversation, turn_id):
        got = await turned(home_id, conversation, turn_id, 30, 20)
        assert body(got)["at_rest"] is True and shows(got, (13, 8))
        (kept,) = await services.get(Looks).in_conversation(home_id, conversation)
        assert kept.call_id == "c1"


@sync
@pytest.mark.changes("camera_turn")
async def test_a_turn_that_moved_the_camera_says_it_changed_and_one_at_its_limit_does_not(db_url: str) -> None:
    async with rig(db_url) as (house, home_id, conversation, turn_id):
        assert (await turned(home_id, conversation, turn_id, 30, 0)).changed is True
        house.position = (20, 10)
        assert (await turned(home_id, conversation, turn_id, 30, 0)).changed is False


@sync
async def test_a_turn_of_nothing_is_refused_and_the_house_is_not_asked(db_url: str) -> None:
    async with rig(db_url) as (house, home_id, conversation, turn_id):
        got = await turned(home_id, conversation, turn_id, 0, 0)
        assert got.is_error and got.content.startswith("zero") and got.images == ()
        assert house.done == [] and house.reads == 0


@sync
async def test_a_camera_with_nothing_set_to_turn_it_is_refused_and_listed_as_not_turning(db_url: str) -> None:
    async with rig(db_url, Turns(turns={})) as (house, home_id, conversation, turn_id):
        got = await turned(home_id, conversation, turn_id, 30, 0)
        assert got.content.startswith("no_device") and "person" in got.content and house.done == []
        assert house.frames == 0
        assert [c["turns"] for c in body(await run(home_id, conversation, turn_id, CAMERAS, {}))["cameras"]] == [False, False]
    async with rig(db_url) as (_, home_id, conversation, turn_id):
        assert [c["turns"] for c in body(await run(home_id, conversation, turn_id, CAMERAS, {}))["cameras"]] == [True, False]


@sync
async def test_a_stored_device_this_household_s_house_does_not_have_moves_nothing(db_url: str) -> None:
    async with rig(db_url, Turns(turns={PORCH: "another-households-motor"})) as (house, home_id, conversation, turn_id):
        got = await turned(home_id, conversation, turn_id, 30, 0)
        assert got.content.startswith("device_gone") and house.done == []


@sync
async def test_an_unavailable_button_is_a_silent_source_and_nothing_is_pressed(db_url: str) -> None:
    async with rig(db_url) as (house, home_id, conversation, turn_id):
        house.things = [replace(s, state="unavailable") if s.id == PAN.plus else s for s in house.things]
        got = await turned(home_id, conversation, turn_id, 30, 0)
        assert got.content.startswith("unreachable") and house.done == []


@sync
async def test_a_move_the_house_refuses_part_way_is_not_reported_as_no_move(db_url: str) -> None:
    async with rig(db_url) as (house, home_id, conversation, turn_id):
        house.refuses = TILT.plus
        got = await turned(home_id, conversation, turn_id, 30, 20)
        assert got.content.startswith("refused") and "in part" in got.content
        assert house.position == (13, 10)


@sync
async def test_a_camera_already_at_its_limit_says_so_and_gives_no_picture(db_url: str) -> None:
    async with rig(db_url) as (house, home_id, conversation, turn_id):
        house.position = (20, 10)
        got = await turned(home_id, conversation, turn_id, 30, 0)
        assert got.content.startswith("at_limit") and got.images == ()
        assert await services.get(Looks).in_conversation(home_id, conversation) == []


@sync
async def test_keyframes_from_before_the_move_are_waited_out(db_url: str) -> None:
    async with rig(db_url) as (house, home_id, conversation, turn_id):
        house.stale = 4
        assert shows(await turned(home_id, conversation, turn_id, 30, 0), (13, 10))


@sync
async def test_a_stream_that_gives_no_new_frame_is_neither_a_picture_nor_a_limit(db_url: str) -> None:
    async with rig(db_url) as (house, home_id, conversation, turn_id):
        house.stuck = True
        got = await turned(home_id, conversation, turn_id, 30, 0)
        assert got.content.startswith("stale") and got.images == ()


@sync
async def test_the_frame_from_before_coming_back_is_not_counted_toward_a_limit(db_url: str) -> None:
    async with rig(db_url) as (house, home_id, conversation, turn_id):
        house.stale, house.stuck, house.on_the_way = 1, True, [(10, 10)]
        got = await turned(home_id, conversation, turn_id, 30, 0)
        assert got.content.startswith("stale") and got.images == ()


@sync
async def test_a_frame_from_mid_move_is_not_taken_for_the_camera_at_rest(db_url: str) -> None:
    async with rig(db_url) as (house, home_id, conversation, turn_id):
        house.on_the_way = [(11, 10), (12, 10)]
        got = await turned(home_id, conversation, turn_id, 30, 0)
        assert body(got)["at_rest"] is True and shows(got, (13, 10))


@sync
async def test_a_picture_that_never_settles_is_returned_marked_as_not_at_rest(db_url: str) -> None:
    async with rig(db_url) as (house, home_id, conversation, turn_id):
        house.on_the_way = [(n % 2 * 9, n % 2 * 9) for n in range(1000)]
        got = await turned(home_id, conversation, turn_id, 30, 0)
        assert body(got)["at_rest"] is False and "note" in body(got)


@sync
async def test_the_log_says_source_outcome_and_time_never_a_camera_or_a_picture(
        db_url: str, caplog: pytest.LogCaptureFixture) -> None:
    async with rig(db_url) as (_, home_id, conversation, turn_id):
        with caplog.at_level(logging.DEBUG):
            await turned(home_id, conversation, turn_id, 30, 0)
        (fields,) = [r.__dict__["fields"] for r in caplog.records if r.getMessage() == "camera.turn"]
        assert (fields["source"], fields["outcome"], sorted(fields)) == (NAME, "moved", ["duration_ms", "outcome", "source"])
        assert "Porch" not in caplog.text and "zq_porch" not in caplog.text


def test_the_devices_that_turn_are_found_by_translation_key_never_by_name() -> None:
    def row(entity: str, key: str | None, device: str, disabled: str | None = None) -> dict[str, object]:
        return {"entity_id": entity, "translation_key": key, "device_id": device, "disabled_by": disabled}

    rows = [row(PAN.step, "pan_step", "a"), row(PAN.plus, "pan_right", "a"), row(PAN.minus, "pan_left", "a"),
            row("number.pan_step", None, "b"), row("button.pan_right", None, "b"), row("button.pan_left", None, "b"),
            row(TILT.step, "tilt_step", "c"), row(TILT.plus, "tilt_up", "c"), row(TILT.minus, "tilt_down", "c", "user")]
    assert pan_tilts(rows, [{"id": "a", "name": "Motor"}]) == (PanTilt("a", "Motor", PAN, None),)


def offering(house: MemoryHouse) -> None:
    services.register(Homes, OneHouse(house))


def test_a_person_sets_only_a_device_their_own_house_offers(client: TestClient, home: People) -> None:
    cid = add(client, home)
    offering(MemoryHouse(turning=[PanTilt(MOTOR, "Motor", PAN, TILT)]))
    catalogue = client.get(settings_url(cid, "catalogue")).json()
    assert catalogue["turners"] == [{"device": MOTOR, "name": "Motor"}]

    def pick(device: str) -> list[dict[str, Any]]:
        return [{"key": "camera_turns", "per_action": [{"action": PORCH, "ids": [device]}]},
                {"key": "camera_invert_pan", "ids": [PORCH]}]

    refused = put(client, cid, 0, pick("another-households-motor"))
    assert (refused.status_code, refused.json()["key"]) == (422, "camera_turns")
    wrote = put(client, cid, 0, pick(MOTOR))
    assert wrote.status_code == 200, wrote.text
    assert wrote.json()["values"] == [{"key": "camera_invert_pan", "ids": [PORCH], "per_action": []},
                                      {"key": "camera_turns", "ids": [], "per_action": [{"action": PORCH, "ids": [MOTOR]}]}]
    offering(MemoryHouse(down=True))
    assert put(client, cid, 1, pick(MOTOR)).status_code == 200, "a device already set is kept while the house is away"
    assert put(client, cid, 2, pick("another-households-motor")).status_code == 503


@pytest.mark.parametrize("row", [{"action": "light.den", "ids": [MOTOR]}, {"action": PORCH, "ids": [MOTOR, "d0c2"]},
                                 {"action": PORCH, "ids": ["not a device"]}])
def test_a_turning_device_is_one_device_for_one_camera(client: TestClient, home: People, row: dict[str, Any]) -> None:
    cid = add(client, home)
    offering(MemoryHouse(turning=[PanTilt(MOTOR, "Motor", PAN, TILT), PanTilt("d0c2", "Other", PAN, TILT)]))
    assert put(client, cid, 0, [{"key": "camera_turns", "per_action": [row]}]).status_code == 422
    assert client.get(settings_url(cid)).json()["revision"] == 0
