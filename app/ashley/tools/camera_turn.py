"""`camera_turn`: move a camera and give her the picture from after the move, or say why not. A still can be older than
the move (a stream's proxy still is its last keyframe), so after `settle_s` the camera is asked every `poll_s` until two
frames that are not the same bytes as each other, nor as the picture from before, agree as fingerprints: the camera is at
rest. Frames are compared as a bench watch compares them (`ashley.watches.bench_frames`, `bench_watch.json`). At rest and
unchanged at `deadline_s` is the limit of that direction. Tunables are data, `camera_turn.json` beside this module;
`settle_s`, `poll_s` and `deadline_s` are not measured against a camera.

Logs `camera.turn` with the source, outcome and duration_ms, never a camera's name or a picture."""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, replace
from pathlib import Path

from .. import logs, services
from ..cameras.cameras import Cameras
from ..cameras.model import (CamerasFailed, CamerasUnavailable, NoStill, NoSuchCamera, NotConnected, NoTurn,
                             NoTurnReason, Still)
from ..files.store import StoreUnavailable
from ..inference.model import Image, ToolCall, ToolResult
from ..looks import config as looks_config
from ..looks import pictures
from ..looks.looks import LooksUnavailable
from ..looks.pictures import CannotPrepare
from ..watches import bench_frames
from . import bench_picture, bench_results
from .camera_specs import turn_arguments

FILE = Path(__file__).with_name("camera_turn.json")
_KEYS = ("max_degrees", "settle_s", "poll_s", "deadline_s")
LOOKS = looks_config.load()
log = logging.getLogger("ashley.cameras")


@dataclass(frozen=True)
class TurnConfig:
    max_degrees: int
    settle_s: float
    poll_s: float
    deadline_s: float


def load() -> TurnConfig:
    """The tunables in `camera_turn.json`. Raises ValueError unless it has exactly its keys, each a number above 0."""
    raw = json.loads(FILE.read_text())
    if set(raw) != set(_KEYS) or any(isinstance(raw[k], bool) or not isinstance(raw[k], int | float) or raw[k] <= 0
                                     for k in _KEYS):
        raise ValueError(f"camera_turn.json has exactly {', '.join(_KEYS)}, each above 0")
    return TurnConfig(int(raw["max_degrees"]), float(raw["settle_s"]), float(raw["poll_s"]), float(raw["deadline_s"]))


CONFIG = load()

_NO_DEVICE = ("nothing is set to turn that camera; a person picks the device that turns it in the connection's "
              "settings. cameras marks the ones that turn")
_NO_TURN: dict[NoTurnReason, str] = {
    "no_device": _NO_DEVICE,
    "device_gone": "the device set to turn that camera is not there now; a person can pick it again in the connection's "
                   "settings",
    "no_axis": "the device that turns that camera does not move that way; leave that direction at 0"}
_SILENT = "the camera's service did not answer, so it was not moved"
_HALF = ("the camera's service did not take the whole move, so it may have moved in part or not at all; camera_look to "
         "see where it points")
_REFUSED = ("the house refused the move, so it may have moved in part or not at all; camera_look to see, and try fewer "
            "degrees")
_UNCHECKED = ("the move was sent, but the camera gave no new picture to check it with; camera_look in a moment, and do "
              "not say where it points until then")


class _Refused(Exception):
    def __init__(self, outcome: str, reason: str) -> None:
        super().__init__(outcome)
        self.outcome, self.reason = outcome, reason


@dataclass(frozen=True)
class _After:
    still: Still
    at_rest: bool


@dataclass
class _Asked:
    source: str | None = None


async def turn(household_id: int, said: tuple[int, int], call: ToolCall, started: float) -> ToolResult:
    """Never raises: the picture after the move, or an error result saying why there is none."""
    asked = _Asked()
    try:
        picture, px, after = await _turned(household_id, said, call, asked)
    except _Refused as e:
        return _failed(call, started, asked, e.outcome, e.reason)
    except CannotPrepare as e:
        return _failed(call, started, asked, e.outcome, e.reason)
    except CamerasUnavailable:
        return _failed(call, started, asked, "unavailable", "the household's connections cannot be read")
    except NotConnected:
        return _failed(call, started, asked, "not_connected", "the household has no camera connected, or has switched "
                       "cameras off")
    except NoSuchCamera:
        return _failed(call, started, asked, "bad_arguments", "camera is not a camera you may look through; cameras "
                       "lists them")
    except NoTurn as e:
        return _failed(call, started, asked, e.reason, _NO_TURN[e.reason])
    except (NoStill, CamerasFailed) as e:
        reason = e.reason if isinstance(e, CamerasFailed) else "no_still"
        return _failed(call, started, asked, reason, _SILENT)
    except (StoreUnavailable, LooksUnavailable):
        return _failed(call, started, asked, "unavailable", "the storage cannot be reached right now, so there is no "
                       "picture; the camera may already have moved")
    _logged(asked, "moved" if after.at_rest else "unsettled", started)
    body: dict[str, object] = {"picture": "follows in this result", "at_rest": after.at_rest}
    if not after.at_rest:
        body["note"] = "the picture was still changing, so the camera may not have stopped; camera_look again to be sure"
    if after.still.taken is not None:
        body["taken"] = after.still.taken.isoformat(timespec="seconds")
    done = bench_results.ok(call, started, body, bytes=len(picture.data), px=px)
    return replace(done, images=(picture,), changed=True)


async def _turned(household_id: int, said: tuple[int, int], call: ToolCall,
                  asked: _Asked) -> tuple[Image, int, _After]:
    given = turn_arguments(dict(call.arguments), CONFIG.max_degrees)
    if given is None:
        raise _Refused("bad_arguments", "camera is a camera id as cameras gives it; right and up are whole degrees from "
                       f"-{CONFIG.max_degrees} to {CONFIG.max_degrees}")
    chosen, right, up = given
    if not right and not up:
        raise _Refused("zero", "right and up are both 0, so nothing would move; give the degrees to turn, or use "
                       "camera_look to see where it points now")
    cameras = services.get(Cameras)
    roster = await cameras.roster(household_id)
    camera = next((c for c in roster.cameras if c.id == chosen), None)
    if camera is None:
        if roster.unread:
            raise CamerasFailed("unreachable")
        raise NoSuchCamera
    asked.source = camera.source
    if not camera.turns:
        raise _Refused("no_device", _NO_DEVICE)
    over = await bench_picture.over_limit(household_id, said[1], call.id, LOOKS.max_looks_per_turn)
    if over is not None:
        raise _Refused("limit", over)
    before = await cameras.look(household_id, chosen)
    before_print = await _print(before)
    try:
        await cameras.turn(household_id, chosen, right, up)
    except CamerasFailed as e:
        raise _Refused(e.reason, _REFUSED if e.reason == "refused" else _HALF) from e
    after = await _at_rest(household_id, chosen, before, before_print)
    made = await asyncio.to_thread(pictures.prepare, after.still.data, None, LOOKS)
    picture = Image("image/jpeg", made.data)
    await bench_picture.keep(household_id, said, call.id, None, None, picture)
    return picture, made.px, after


async def _at_rest(household_id: int, camera: str, before: Still, before_print: str) -> _After:
    """The first frame that shows the camera at rest and moved; at the deadline the newest changed one, marked as not at
    rest. Raises _Refused: `at_limit` when it is at rest and unchanged, `stale` when no frame could tell."""
    deadline = time.monotonic() + CONFIG.deadline_s
    await asyncio.sleep(CONFIG.settle_s)
    last: tuple[bytes, str] | None = None
    newest: _After | None = None
    unmoved = False
    while True:
        still = await _again(household_id, camera)
        if still is not None and still.data != before.data and (last is None or still.data != last[0]):
            print_ = await _print(still)
            moved = _differs(before_print, print_)
            rested = last is not None and not _differs(last[1], print_)
            if moved and rested:
                return _After(still, True)
            unmoved = rested and not moved
            newest = _After(still, False) if moved else None
            last = still.data, print_
        if time.monotonic() >= deadline:
            break
        await asyncio.sleep(CONFIG.poll_s)
    if newest is not None:
        return newest
    if unmoved:
        raise _Refused("at_limit", "the picture did not change, so the camera is at its limit in that direction; do not "
                       "turn it further that way")
    raise _Refused("stale", _UNCHECKED)


async def _again(household_id: int, camera: str) -> Still | None:
    """A frame after the move; None when this ask got none, which a camera that is moving may do."""
    try:
        return await services.get(Cameras).look(household_id, camera)
    except (NoStill, CamerasFailed):
        return None


async def _print(still: Still) -> str:
    try:
        return await asyncio.to_thread(bench_frames.fingerprint, still.data, bench_frames.CONFIG.grid)
    except ValueError as e:
        raise _Refused("bad_result", "what the camera gave was not a picture") from e


def _differs(before: str, after: str) -> bool:
    tuned = bench_frames.CONFIG
    return bench_frames.cells_changed(before, after, tuned.cell_delta) >= tuned.cells_changed


def _failed(call: ToolCall, started: float, asked: _Asked, outcome: str, reason: str) -> ToolResult:
    _logged(asked, outcome, started)
    return bench_results.failed(call, started, outcome, reason)


def _logged(asked: _Asked, outcome: str, started: float) -> None:
    source = {} if asked.source is None else {"source": asked.source}
    logs.info(log, "camera.turn", outcome=outcome, **source, duration_ms=int((time.monotonic() - started) * 1000))
