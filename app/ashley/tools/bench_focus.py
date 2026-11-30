"""Working at a bench by voice (`docs/decisions.md`, "A bench by voice"), offered by `channels.turn_tools` on every voice
turn that names no one by its channel, so the prompt a wake warms is the one its turn sends whoever the voice match then
names; only a voice that named the speaker reaches their benches, and with none `focus_bench` is refused. `focus_bench` makes one of their benches their voice focus (`VoiceFocus`), reopening
a closed one as the bench page's reopen does (`Workshop.reopen`), and takes the rest of the turn there through the turn's
`Arrival`, as `move_page` does a page's; `leave_bench`, offered while the turn is at a bench, ends the focus from their
next words on. She picks the bench by the id listed beside its title in `now`; nothing here matches words."""

import json
import time
from dataclasses import replace

from .. import services
from ..inference.model import ToolCall, ToolResult, ToolSpec
from ..workshop import voice_focus
from ..workshop.model import Bench, Owner
from ..workshop.voice_focus import VoiceFocus, VoiceFocusUnavailable
from ..workshop.workshop import BenchNotFound, Workshop, WorkshopUnavailable
from . import bench_results
from .arrival import Arrival
from .bench_args import BadArguments, check_names
from .tools import Catalogue, Tools

FOCUS, LEAVE = "focus_bench", "leave_bench"
FOCUS_SPEC = ToolSpec(FOCUS, "Work on one of their benches by voice, from here: by bench_id from the list of their benches, "
                      "open or closed (a closed one is opened again). From now on, while they keep talking to you by "
                      "voice, the talk is that bench's and you have its tools.",
                      {"type": "object", "properties": {"bench_id": {"type": "integer", "description": "the bench"}},
                       "required": ["bench_id"]}, outside=False, tier="runs", label="Went to a bench")
LEAVE_SPEC = ToolSpec(LEAVE, "Stop working on the bench by voice: their next words are no longer the bench's. What you "
                      "say in this turn is still said there.", {"type": "object", "properties": {}}, outside=False,
                      tier="runs", label="Left the bench")
INSTRUCTIONS = ("When you know who is talking by their voice, their benches are listed for you, and you can work "
                "with them on one from here. With no list you cannot reach a bench from here, so say so. "
                "When they ask to open, go back to or carry on with one of them, call focus_bench with its bench_id "
                "from the list, open or closed, in the same turn, and do what they asked there. While you are at a "
                "bench by voice, each of their turns is the bench's: you have its tools, what you both say goes into "
                "its talk, and your replies are still heard in this room, so keep them short. When they are done with "
                "it, or talk about something that is not the bench's work, call leave_bench. Never tell them to go to "
                "the bench themselves.")
CONFIG = voice_focus.load()


class BenchFocusTools(Tools):
    def __init__(self, household_id: int, person_id: int | None, arrival: Arrival | None, at: int | None) -> None:
        """`person_id` is whom the voice named, None for no one; `at` is the bench the turn is at, None while it is at
        none."""
        self._owner = None if person_id is None else Owner(household_id, person_id)
        self._arrival = arrival
        self._at = at

    async def catalogue(self) -> Catalogue:
        """`focus_bench`, and `leave_bench` while the turn is at a bench; in `now` the person's benches (`_listed`)."""
        specs = (FOCUS_SPEC, LEAVE_SPEC) if self._at is not None else (FOCUS_SPEC,)
        return Catalogue(specs, INSTRUCTIONS, now=await self._listed())

    async def _listed(self) -> str | None:
        """One line of JSON per bench: the open ones changed most recently first, then the `closed_listed` most recently
        closed; and the bench the turn is at. None when the voice named no one, the Workshop is out of reach or there is
        nothing to say."""
        owner = self._owner
        if owner is None:
            return None
        try:
            shop = services.get(Workshop)
            opened, closed = await shop.open_benches(owner), await shop.closed_benches(owner)
        except WorkshopUnavailable:
            return None
        recent = sorted(opened, key=lambda b: (b.last_changed_at or b.opened_at, b.id), reverse=True)
        lines = [_line(b) for b in (*recent, *closed[:CONFIG.closed_listed])]
        at = [] if self._at is None else ["", f"You are at bench {self._at} by voice now."]
        return "\n".join(["# Their benches", "", *lines, *at]) if lines or at else None

    async def call(self, call: ToolCall) -> ToolResult:
        """Never raises: no one named by voice, a bench that is not the person's, a bad argument, or the Workshop or the
        focus out of reach is an error result, and nothing is focused. Each call logs one `tools.call` with the bench id."""
        started = time.monotonic()
        owner = self._owner
        if call.name not in (FOCUS, LEAVE):
            return bench_results.failed(call, started, "unknown_tool", f"no tool named {call.name}")
        if owner is None:
            return bench_results.failed(call, started, "no_speaker", "their voice was not recognised, so their benches "
                                        "cannot be reached from here")
        if call.name == LEAVE:
            return await self._leave(call, owner, started)
        bench_id = call.arguments.get("bench_id")
        try:
            check_names(call.arguments, FOCUS_SPEC)
        except BadArguments as e:
            return bench_results.failed(call, started, "bad_arguments", str(e))
        if not isinstance(bench_id, int) or isinstance(bench_id, bool):
            return bench_results.failed(call, started, "bad_arguments", "a bench is named by its bench_id")
        try:
            found = await _opened(owner, bench_id)
            held = found is not None and await services.get(VoiceFocus).hold(owner, bench_id)
        except (WorkshopUnavailable, VoiceFocusUnavailable):
            return bench_results.failed(call, started, "unavailable", "their benches cannot be reached right now")
        if found is None or not held:
            return bench_results.failed(call, started, "no_such_bench", "that is not one of their benches",
                                        bench=bench_id)
        bench, reopened = found
        if self._arrival is not None:
            self._arrival.moved(bench_id)
        body: dict[str, object] = {"bench_id": bench_id, "title": bench.title, "reopened": reopened}
        return replace(bench_results.ok(call, started, body, bench=bench_id, reopened=reopened), changed=True)

    async def _leave(self, call: ToolCall, owner: Owner, started: float) -> ToolResult:
        try:
            ended = await services.get(VoiceFocus).end(owner)
        except VoiceFocusUnavailable:
            return bench_results.failed(call, started, "unavailable", "the bench cannot be left right now")
        return replace(bench_results.ok(call, started, {"ended": ended}, bench=self._at, ended=ended), changed=ended)


async def _opened(owner: Owner, bench_id: int) -> tuple[Bench, bool] | None:
    """`owner`'s bench `bench_id`, open, and whether it was reopened for this; None when it is not theirs. Raises
    WorkshopUnavailable."""
    shop = services.get(Workshop)
    found = next((b for b in await shop.open_benches(owner) if b.id == bench_id), None)
    if found is not None:
        return found, False
    if not any(b.id == bench_id for b in await shop.closed_benches(owner)):
        return None
    try:
        return await shop.reopen(owner, bench_id), True
    except BenchNotFound:
        return None


def _line(bench: Bench) -> str:
    return json.dumps({"bench_id": bench.id, "title": bench.title, "closed": bench.closed_at is not None},
                      ensure_ascii=False)
