"""Carrying out a proposal the person agreed to by a tap (`docs/decisions.md`, "Every proposal is answered by a tap"),
once it is taken: through the tool that proposed it, by the same code its confirm tool runs on a yes in words
(`reminder_agreed.agreed`, `HouseChangeTools.carry`). Held calls are carried out by `ashley.tools.outside`."""

import time

from ..inference.model import ToolCall, ToolResult
from ..senses.proposal_payloads import HeldCalls, HouseChange, Payload
from ..senses.deposits import DepositsUnavailable
from ..senses.proposals import Proposal
from ..senses.wakes import WakesUnavailable
from . import bench_results, house_change, reminder_agreed, reminder_specs
from .bench_args import BadArguments
from .house_change import HouseChangeTools
from .tools import ToolsUnavailable


async def ready(proposal: Proposal[Payload]) -> bool:
    """Whether what `proposal` asks for could be done now: a change to the house needs a house she may change. Asked
    before the proposal is taken, so one that cannot run keeps waiting. Raises ToolsUnavailable."""
    if not isinstance(proposal.payload, HouseChange):
        return True
    return await HouseChangeTools(proposal.household_id, proposal.made_by, private=True).ready()


async def carry(call_id: str, proposal: Proposal[Payload]) -> ToolResult:
    """`proposal`, already taken, carried out for the person it was made to; what goes wrong is an error result. Raises
    ValueError for held calls, which run through the turn's own tools."""
    household, person, payload = proposal.household_id, proposal.made_by, proposal.payload
    if isinstance(payload, HeldCalls):
        raise ValueError("held calls are carried out by the turn's tools")
    if isinstance(payload, HouseChange):
        return await HouseChangeTools(household, person, private=True).carry(
            ToolCall(call_id, house_change.CONFIRM, {}), payload)
    call, started = ToolCall(call_id, reminder_specs.ARM, {}), time.monotonic()
    try:
        return await reminder_agreed.agreed(call, started, payload, household, person)
    except BadArguments as e:
        return bench_results.failed(call, started, "bad_arguments", str(e))
    except (ToolsUnavailable, WakesUnavailable, DepositsUnavailable):
        return bench_results.failed(call, started, "unavailable", "reminders cannot be reached right now")
