"""`house_change` as a check of an open-ended errand has it (`channels.turn_tools`): she may find that an automation, a
script or a helper would do the errand's work better than looking again, and writes it, and it is held for the person's OK
(`tier` `asks`, so `outside.Outside` holds it as it holds any call), never written by the check. An errand asks once:
after a no, or while no answer is recorded, a later check is refused another, and after a yes it may ask for the next
(`senses.asked`). It never offers `house_confirm` or `house_decline`: a check answers for no one."""

import time
from dataclasses import replace

from .. import services
from ..home_assistant.change import Change, check
from ..inference.model import Tier, ToolCall, ToolResult, ToolSpec
from ..senses.wakes import Wakes, WakesUnavailable
from . import bench_results, house_args as args, outside_summary, proposal_args
from .house_change import CHANGE, CHANGE_SPEC, HouseChangeTools
from .tools import Catalogue, Tools, Unshown

WRITE = "write"
_FIELDS = ("op", "kind", "id", "data")
WRITE_SPEC: ToolSpec = replace(CHANGE_SPEC, description=(
    "Propose an automation, script or helper that would do this errand's work better than looking again and again. It is "
    "held for the person's OK with all of it shown, and written and switched on only once they agree. data is the config "
    "object; id only to replace an existing one."), parameters={
        "type": "object", "properties": {
            "op": {"type": "string", "enum": [WRITE]},
            "kind": {"type": "string", "enum": ["automation", "script", "helper"]},
            "id": {"type": "string", "description": "The id of the config it replaces."},
            "data": {"type": "string", "description": "A JSON object in text: the config."}, **proposal_args.PROPERTIES},
        "required": ["op", "kind", "data"]})
INSTRUCTIONS = (
    "If an automation or script would do this errand's work better than checking, write it with house_change. On a check "
    "it is held for the person's OK and nothing is written until they agree. Put all it needs in this one check, since "
    "an errand asks once, and carry on: set your next check with check_again, which tells you their answer.")
ASKED_BEFORE = ("This errand already asked them for a change to the house and has no yes, so it is not asked again. "
                "Carry on by checking.")
UNREADABLE = "What this errand asked before cannot be read right now, so nothing was asked. Carry on by checking."


class ErrandHouseTools(Tools):
    def __init__(self, source: HouseChangeTools, household_id: int, person_id: int, wake_id: int, *, named: bool) -> None:
        """`source` on the check that is occurrence `wake_id` of the errand of `person_id`. `named` is whether the person
        agreed to `house_change` for it: without that, writing a config for their OK is all it does."""
        self._source, self._household_id, self._person_id = source, household_id, person_id
        self._wake_id, self._named = wake_id, named

    async def catalogue(self) -> Catalogue:
        """`house_change` alone, and nothing where the household has no house she may change. Raises ToolsUnavailable."""
        got = await self._source.catalogue()
        specs = tuple(s if self._named else WRITE_SPEC for s in got.specs if s.name == CHANGE)
        return replace(got, specs=specs, instructions=INSTRUCTIONS if specs else None)

    async def tier(self, call: ToolCall) -> Tier | None:
        return "asks" if _writes(call) else await self._source.tier(call)

    async def connection(self, call: ToolCall) -> int | None:
        return await self._source.connection(call)

    async def shown(self, call: ToolCall) -> str | None:
        """A write with its whole config, for the person to read. Raises Unshown for one that is not well formed, and
        when this errand may not ask again."""
        if not _writes(call):
            return await self._source.shown(call)
        try:
            args.only(call.arguments, CHANGE, _FIELDS)
            data = args.mapping(call.arguments, "data")
            check(Change(WRITE, args.required(call.arguments, "kind"), args.text(call.arguments, "id"), data))
        except ValueError as e:
            raise Unshown(str(e)) from e
        if not data:
            raise Unshown("data is the config object to write")
        await self._may_ask()
        return outside_summary.summary(CHANGE_SPEC.label or CHANGE, {**call.arguments, "data": data})

    async def call(self, call: ToolCall) -> ToolResult:
        """Never raises, and never writes a config: a write reaches the house only from the person's own turn."""
        if call.name != CHANGE:
            return bench_results.failed(call, time.monotonic(), "unknown_tool", f"no tool named {call.name}")
        if _writes(call) or not self._named:
            return bench_results.failed(call, time.monotonic(), "needs_person", "a check only proposes writing an "
                                        "automation, script or helper, for the person's OK; nothing was changed")
        return await self._source.call(call)

    async def _may_ask(self) -> None:
        """Raises Unshown when the last change to the house an earlier check of this errand asked for has no yes."""
        try:
            wakes = services.get(Wakes)
            first = (await wakes.first_checks(self._household_id, (self._wake_id,))).get(self._wake_id, self._wake_id)
            checks = await wakes.errand_checks(self._household_id, self._person_id, first)
        except WakesUnavailable as e:
            raise Unshown(UNREADABLE) from e
        before = [c.asked for c in checks if c.id < self._wake_id and c.asked is not None and CHANGE in c.asked.tools]
        if before and before[-1].answer != "agreed":
            raise Unshown(ASKED_BEFORE)


def _writes(call: ToolCall) -> bool:
    op = call.arguments.get("op")
    return call.name == CHANGE and isinstance(op, str) and op.strip() == WRITE
