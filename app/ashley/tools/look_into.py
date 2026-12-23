"""`look_into`: something the person asked that takes longer than a reply, started now and told at her next reply to them
(`docs/decisions/runs-and-jobs.md`, "A slow ask is an errand held for her next reply"). It sets an open-ended errand whose
first check is due at once and whose route is `next_reply` (`ashley.senses.wakes.Reminder`), so its turns only read, are
taken up by any pod under the lease, and end by its time. Its limits are data, `look_into.json` beside this module:
`hours` it may run and `max_running` a person may have at once. Logs `tools.call` with the outcome and wake id, never
what is looked into."""

import json
import time
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .. import services
from ..inference.model import ToolCall, ToolResult, ToolSpec
from ..senses.wakes import MAX_BRIEF, Reminder, Wakes, WakesUnavailable
from ..undo import Undo
from . import bench_results, reminder_agreed, tainted
from .bench_args import BadArguments, check_names
from .errand_step import CONFIG as ERRAND
from .tools import Catalogue, Tools

FILE = Path(__file__).with_name("look_into.json")
LOOK_INTO = "look_into"


@dataclass(frozen=True)
class LookIntoConfig:
    hours: float
    max_running: int


def load() -> LookIntoConfig:
    """The limits shipped in `look_into.json`. Raises ValueError when one is missing, unknown, not positive, or longer
    than an errand may run."""
    raw = json.loads(FILE.read_text())
    if set(raw) != set(LookIntoConfig.__dataclass_fields__):
        raise ValueError(f"look_into.json has exactly {sorted(LookIntoConfig.__dataclass_fields__)}")
    made = LookIntoConfig(float(raw["hours"]), int(raw["max_running"]))
    if not 0 < made.hours <= ERRAND.max_hours or made.max_running <= 0:
        raise ValueError("look_into limits are positive, and hours at most an errand's")
    return made


CONFIG = load()

SPEC = ToolSpec(LOOK_INTO, "Start looking into something they asked that takes longer than this reply (several searches, "
                "comparing sources, reading a lot), then answer at once that you are on it. You go on after this reply, "
                "only reading, and tell them what you found the next time you talk. What a look-up or two answers, "
                "answer now instead. Returns that it has started.", {
                    "type": "object",
                    "properties": {"what": {"type": "string", "maxLength": MAX_BRIEF, "description":
                                            "what to find out, in full, with any names, places, dates and limits: you "
                                            "see only this while you look"}},
                    "required": ["what"],
                }, outside=False, tier="runs", label="Started looking into something")


class LookIntoTools(Tools):
    def __init__(self, household_id: int, person_id: int, turn: tuple[int, int]) -> None:
        """For `person_id`, who asked in the conversation and person turn `turn` and alone is told what is found."""
        self._household_id, self._person_id, self._turn = household_id, person_id, turn

    async def catalogue(self) -> Catalogue:
        return Catalogue((SPEC,), None)

    async def call(self, call: ToolCall) -> ToolResult:
        """Never raises: an unknown tool, a bad argument, too many running or the store out of reach is an error
        result."""
        started = time.monotonic()
        if call.name != LOOK_INTO:
            return bench_results.failed(call, started, "unknown_tool", f"no tool named {call.name}")
        try:
            check_names(call.arguments, SPEC)
            return await self._start(call, started, _what(call.arguments.get("what")))
        except BadArguments as e:
            return bench_results.failed(call, started, "bad_arguments", str(e))
        except WakesUnavailable:
            return bench_results.failed(call, started, "unavailable", "it cannot be started right now")

    async def _start(self, call: ToolCall, started: float, what: str) -> ToolResult:
        running = [s for s in await services.get(Wakes).reminders(self._household_id, self._person_id)
                   if s.state == "scheduled" and s.reminder.route == "next_reply"
                   and s.reminder.person_id == self._person_id]
        if len(running) >= CONFIG.max_running:
            return bench_results.failed(call, started, "too_many", f"you are already looking into {len(running)} things "
                                        "for them; tell them so, and offer to cancel one or do this after")
        now = datetime.now(UTC)
        errand = Reminder(self._household_id, self._person_id, self._person_id, what, now, None, route="next_reply",
                          taint=tainted.current(), made_in=self._turn, ends_at=now + timedelta(hours=CONFIG.hours))
        made = await services.get(Wakes).schedule(errand)
        return replace(bench_results.ok(call, started, {"started": made, "told": "at your next reply after it is done"},
                                        wake=made), undo=Undo("reminder_cancel", str(made)), changed=True,
                       shown=reminder_agreed.handoff(errand, made, self._person_id))


def _what(raw: object) -> str:
    if not isinstance(raw, str) or not raw.strip() or len(raw) > MAX_BRIEF or "\x00" in raw:
        raise BadArguments(f"what is what to find out, 1 to {MAX_BRIEF} characters")
    return raw
