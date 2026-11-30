"""Her bench watch, for one turn of a bench's talk (`channels.turn_tools`): `bench_watch` keeps her looking at the bench
through a camera the person switched on while the work is physical, and `bench_watch_stop` ends that by its camera. A
watch is a `bench_watch` row (`ashley.watches.bench_watch`) armed on this bench with her reason as its brief, the longest
she goes without looking within the data's cap, and the picture now as its baseline; it ends when the bench closes and
at the kind's longest run. One camera has one bench watch, so starting again replaces it. Offered while the household
has a camera source on. Arguments and results are never logged; `tools.call` carries the outcome and the watch id."""

import time
from dataclasses import replace
from datetime import UTC, datetime

from .. import services
from ..cameras.cameras import Cameras
from ..cameras.model import CamerasUnavailable, NotConnected
from ..inference.model import ToolCall, ToolResult, ToolSpec
from ..watches import arming, bench_frames
from ..watches.arming import Ask, Seen
from ..watches.bench_watch import NAME, frame_of
from ..watches.config import CONFIG
from ..watches.model import MAX_BRIEF, ReadFailed
from ..watches.watches import Watches, WatchesUnavailable
from . import bench_results, tainted
from .bench_args import BadArguments, check_names
from .tools import Catalogue, Tools, ToolsUnavailable
from .watch_agreed import HINTS

START, STOP = "bench_watch", "bench_watch_stop"
INSTRUCTIONS = ("While the person works with their hands at this bench (soldering, wiring, assembling) and wants you to "
                "keep an eye on it, bench_watch keeps you looking through one of the cameras cameras lists: you are woken "
                "with a fresh look whenever the picture changes, and at least every every_s seconds. Give the reason it "
                "is for; it is all you will see of why when you are woken. It stops when the bench closes or after a few "
                "hours; stop it yourself with bench_watch_stop once the work it was for is done.")
_CAMERA = {"type": "string", "description": "the camera, by the id cameras gives"}


def specs() -> tuple[ToolSpec, ToolSpec]:
    every = {"type": "integer", "minimum": bench_frames.CONFIG.min_every_s, "maximum": bench_frames.CONFIG.max_every_s,
             "description": "the longest you go without looking, in seconds; a change in the picture wakes you sooner"}
    reason = {"type": "string", "minLength": 1, "maxLength": MAX_BRIEF,
              "description": "what you are watching for, in a line: the task and what would be worth saying"}
    return (
        ToolSpec(START, "Keep looking at this bench through a camera while the person works, woken with a fresh look "
                 "when the picture changes or every_s passes. Replaces a bench watch already on that camera.",
                 {"type": "object", "required": ["camera", "reason", "every_s"],
                  "properties": {"camera": _CAMERA, "reason": reason, "every_s": every}},
                 outside=True, tier="runs", label="Started watching the bench"),
        ToolSpec(STOP, "Stop the bench watch on a camera.",
                 {"type": "object", "required": ["camera"], "properties": {"camera": _CAMERA}},
                 outside=False, tier="runs", label="Stopped watching the bench"))


class BenchWatchTools(Tools):
    def __init__(self, household_id: int, person_id: int, bench_id: int) -> None:
        self._household_id, self._person_id, self._bench_id = household_id, person_id, bench_id

    async def catalogue(self) -> Catalogue:
        """No tools while the household has no camera source on. Raises ToolsUnavailable when its link cannot be read."""
        try:
            served = await services.get(Cameras).connected(self._household_id)
        except CamerasUnavailable as e:
            raise ToolsUnavailable("cameras unavailable") from e
        return Catalogue(specs(), INSTRUCTIONS) if served else Catalogue((), None)

    async def call(self, call: ToolCall) -> ToolResult:
        """Never raises: an unknown tool, a bad argument, a camera she may not look through or the store out of reach is
        an error result."""
        started = time.monotonic()
        try:
            if call.name == START:
                return await self._start(call, started)
            if call.name == STOP:
                return await self._stop(call, started)
            return bench_results.failed(call, started, "unknown_tool", f"no tool named {call.name}")
        except BadArguments as e:
            return bench_results.failed(call, started, "bad_arguments", str(e), bench=self._bench_id)
        except (WatchesUnavailable, CamerasUnavailable):
            return bench_results.failed(call, started, "unavailable", "watches or cameras cannot be reached right now",
                                        bench=self._bench_id)

    async def _start(self, call: ToolCall, started: float) -> ToolResult:
        start = specs()[0]
        check_names(call.arguments, start)
        camera, reason = _camera(call.arguments.get("camera")), _reason(call.arguments.get("reason"))
        try:
            every_s = bench_frames.every_of(call.arguments.get("every_s"))
        except ValueError as e:
            raise BadArguments(str(e)) from e
        title = await self._title(camera)
        if title is None:
            return bench_results.failed(call, started, "not_found", "camera is not a camera you may look through; "
                                        "cameras lists them", bench=self._bench_id)
        frame = await frame_of(self._household_id, camera)
        if isinstance(frame, ReadFailed):
            return bench_results.failed(call, started, frame.reason, HINTS[frame.reason], bench=self._bench_id)
        target, now = bench_frames.target_of(camera, every_s), datetime.now(UTC)
        items, _ = bench_frames.next_items(camera, None, frame, now, now, every_s)
        ask = Ask(self._household_id, self._person_id, self._bench_id, NAME, target, CONFIG.kinds[NAME].handoff_until,
                  None, None, reason, taint=tainted.current(), made_in=tainted.made_in())
        try:
            armed = await arming.start(ask, Seen(title, items), now)
        except ValueError as e:
            raise BadArguments(str(e)) from e
        replaced = await self._end(camera, keep=target)
        body: dict[str, object] = {"watching": title, "every_s": every_s, "hours": CONFIG.kinds[NAME].hours,
                                   "replaced": replaced > 0}
        return replace(bench_results.ok(call, started, body, outside=True, bench=self._bench_id, watch=armed.id),
                       changed=True)

    async def _stop(self, call: ToolCall, started: float) -> ToolResult:
        check_names(call.arguments, specs()[1])
        if not await self._end(_camera(call.arguments.get("camera"))):
            return bench_results.failed(call, started, "not_found", "there is no bench watch on that camera",
                                        bench=self._bench_id)
        return replace(bench_results.ok(call, started, {"stopped": True}, bench=self._bench_id), changed=True)

    async def _end(self, camera: str, keep: str | None = None) -> int:
        """End the person's live bench watches on `camera` but the one whose target is `keep`; how many there were.
        Raises WatchesUnavailable."""
        store = services.get(Watches)
        found = [w for w in await store.live(self._household_id, self._person_id)
                 if w.kind == NAME and w.target != keep and (bench_frames.parse(w.target) or ("",))[0] == camera]
        for w in found:
            await store.disarm(self._household_id, self._person_id, NAME, w.target)
        return len(found)

    async def _title(self, camera: str) -> str | None:
        """The camera's title when it is one she may look through, else None. Raises CamerasUnavailable."""
        try:
            roster = await services.get(Cameras).roster(self._household_id)
        except NotConnected:
            return None
        return next((c.title for c in roster.cameras if c.id == camera), None)


def _camera(raw: object) -> str:
    if not isinstance(raw, str) or not raw.strip() or len(raw) > 200:
        raise BadArguments("camera is a camera id as cameras gives it")
    return raw.strip()


def _reason(raw: object) -> str:
    if not isinstance(raw, str) or not raw.strip() or len(raw) > MAX_BRIEF or "\x00" in raw:
        raise BadArguments(f"reason is 1 to {MAX_BRIEF} characters")
    return raw.strip()
