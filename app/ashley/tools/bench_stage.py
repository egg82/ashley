"""Her hand on the stage of a chat's bench view, the large one-result screen read with hands busy
(`channels.turn_tools`, offered with the bench tools of a chat's own bench): one tool, `bench_stage`, naming a result by
its piece id. It publishes `ashley.live.events.BenchStaged` to the person's screens and changes nothing on the bench."""

import time

from .. import services
from ..inference.model import ToolCall, ToolResult, ToolSpec
from ..live.events import BenchStaged, Shown
from ..live.live import Live, load as live_config
from ..live.screens import Screens, ScreensUnavailable
from ..workshop.model import Owner
from ..workshop.workshop import BenchNotFound, Workshop, WorkshopUnavailable
from . import bench_results
from .tools import Catalogue, Tools

NAME = "bench_stage"
SPEC = ToolSpec(NAME, "Put one result large on the stage of this chat's bench view, the screen they read standing with "
                "their hands busy, when they ask to see it or to go back. `piece_id` is the result; leave it out to go "
                "back to the newest. It changes nothing on the bench, and there is nothing to undo.",
                {"type": "object", "properties": {"piece_id": {"type": "integer"}}, "required": []},
                outside=False, tier="runs")
PRESENT_S = live_config().present_s


class BenchStageTools(Tools):
    def __init__(self, household_id: int, person_id: int, bench_id: int, chat_id: int) -> None:
        self._owner = Owner(household_id, person_id)
        self._bench = bench_id
        self._chat = chat_id

    async def catalogue(self) -> Catalogue:
        return Catalogue((SPEC,), "")

    async def call(self, call: ToolCall) -> ToolResult:
        """Never raises. A piece that is not on the bench (removed or shelved too), or no bench view of this chat in
        the foreground, is an error result and moves nothing. Each call logs one `tools.call` with ids and counts."""
        started = time.monotonic()
        if call.name != NAME:
            return bench_results.failed(call, started, "unknown_tool", f"no tool named {call.name}")
        piece_id = call.arguments.get("piece_id")
        if set(call.arguments) - {"piece_id"} or (piece_id is not None and type(piece_id) is not int):
            return bench_results.failed(call, started, "bad_arguments", "the only argument is piece_id, a number")
        try:
            if piece_id is not None:
                view = await services.get(Workshop).read(self._owner, self._bench)
                if not any(p.id == piece_id for p in view.pieces):
                    return bench_results.failed(
                        call, started, "no_such_piece", "that piece is not on this bench (it may have been removed "
                        "or shelved); bench_read lists what is. Nothing moved", bench=self._bench, piece=piece_id)
            screens = await services.get(Screens).open_screens(self._owner.household_id, PRESENT_S)
        except (BenchNotFound, WorkshopUnavailable, ScreensUnavailable):
            return bench_results.failed(call, started, "unavailable", "their screens or the bench cannot be read right "
                                        "now; nothing moved", bench=self._bench)
        showing = sum(1 for s in screens
                      if s.person_id == self._owner.person_id and s.bench_chat == self._chat and s.visible)
        if not showing:
            return bench_results.failed(
                call, started, "no_view", "no bench view of this chat is on screen, so nothing was shown. Tell them "
                f"it opens at /chat/{self._chat}/bench", bench=self._bench)
        services.get(Live).publish(BenchStaged(Shown(self._owner.household_id, self._owner.person_id), self._chat,
                                               piece_id))
        return bench_results.ok(call, started, {"on_stage": "newest" if piece_id is None else piece_id,
                                                "screens": showing}, bench=self._bench, piece=piece_id,
                                screens=showing)
