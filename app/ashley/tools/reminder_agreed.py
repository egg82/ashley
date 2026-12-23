"""What agreeing to a reminder she proposed does, for `arm_reminder` (a yes in words) and a tap (`tools.proposal_carry`)
alike: a money rule armed, a watch armed, a reminder changed or scheduled."""

from dataclasses import replace
from datetime import UTC, datetime

from .. import services
from ..inference.model import ToolCall, ToolResult
from ..receipts import Shown
from ..senses.deposit_rule import describe
from ..senses.deposits import Deposits
from ..senses.proposal_payloads import MoneyRule, ReminderChange, ReminderPayload, WatchSchedule
from ..senses.wakes import Reminder, Wakes
from . import bench_results, watch_agreed


async def agreed(call: ToolCall, started: float, payload: ReminderPayload, household_id: int, speaker_id: int) -> ToolResult:
    """What agreeing to `payload` does: arms its money rule, makes the change it proposed, or schedules it.
    Raises BadArguments, ToolsUnavailable, WakesUnavailable and DepositsUnavailable."""
    if isinstance(payload, WatchSchedule):
        return await watch_agreed.arm_agreed(call, started, payload)
    r = payload.reminder
    if isinstance(payload, MoneyRule):
        rule = payload.rule
        made = await services.get(Deposits).arm(Reminder(r.household_id, r.person_id, r.made_by, r.brief,
                                                         datetime.now(UTC), None, route=r.route, tools=r.tools,
                                                         taint=r.taint, made_in=r.made_in, device_id=r.device_id),
                                                rule)
        return replace(bench_results.ok(call, started, {"id": made, "when": describe(rule)}, wake=made), changed=True)
    if isinstance(payload, ReminderChange):
        if not await services.get(Wakes).edit(household_id, speaker_id, payload.target, r):
            return bench_results.failed(call, started, "not_found", "that reminder has fired or is gone")
        return replace(bench_results.ok(call, started, {"changed": payload.target}, wake=payload.target), changed=True)
    made = await services.get(Wakes).schedule(r)
    return replace(bench_results.ok(call, started, {"id": made}, wake=made), changed=True,
                   shown=handoff(r, made, speaker_id))


def handoff(reminder: Reminder, made: int, speaker_id: int) -> tuple[Shown, ...]:
    """The errand `remind` or agreeing to it (`arm_reminder`) just started, brought up beside her words as `show_card`
    brings a card up, since starting it is her own act: an errand (`ends_at`) for the speaker, by its first check, which is its own id; nothing for a
    reminder or an errand for someone else, whose card the speaker cannot read."""
    if reminder.ends_at is None or reminder.person_id != speaker_id:
        return ()
    return (Shown("errand", f"open_errand:{made}"),)
