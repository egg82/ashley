"""What agreeing to a proposal would do, in words code writes from every field that decides it: the line beside Agree
(`ashley.channels.board`), which the person may tap without having read her message."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from ..criteria.condition import Condition
from ..senses.deposit_rule import describe
from ..senses.proposal_payloads import HeldCalls, HouseChange, MoneyRule, Payload, ReminderChange, WatchSchedule
from ..senses.repeat import Repeat
from ..senses.wakes import Reminder
from . import outside_summary, watch_conditions

_UNIT = {"daily": "day", "weekly": "week", "monthly": "month", "yearly": "year"}
_NTH = {1: "first", 2: "second", 3: "third", 4: "fourth", -1: "last"}
_DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


@dataclass(frozen=True)
class Known:
    """What a reminder's words need beyond its payload: the household's `zone`, its people's `names` by id, and the
    `briefs` of the person's reminders by wake id, which name the one a change replaces."""

    zone: ZoneInfo
    names: Mapping[int, str]
    briefs: Mapping[int, str]


def said(payload: Payload, known: Known | None) -> str:
    """The line for `payload`. Raises ValueError for a reminder's or watch's with no `known`."""
    if isinstance(payload, HeldCalls):
        return "; ".join(c.summary for c in payload.calls)
    if isinstance(payload, HouseChange):
        return _house(payload)
    if known is None:
        raise ValueError("a reminder is worded in its household's time")
    r = payload.reminder
    if isinstance(payload, MoneyRule):
        return f"On {describe(payload.rule)}: {_text(r, known)}{_uses(r)}"
    if isinstance(payload, WatchSchedule):
        return _watch(payload)
    line = f"{_text(r, known)} ({_when(r, known.zone)}){_uses(r)}"
    if isinstance(payload, ReminderChange):
        old = known.briefs.get(payload.target)
        return f"Change a reminder to: {line}" if old is None else f"Change the reminder \u201c{old}\u201d to: {line}"
    return line


def _house(payload: HouseChange) -> str:
    """The change's own line, with the things it would act on and every value it sends."""
    change = payload.change
    if change.op != "perform":
        return payload.summary
    sent = {**({"things": list(change.ids)} if change.ids else {}), **outside_summary.plain(change.data)}
    return outside_summary.summary(payload.summary, sent)


def _text(r: Reminder, known: Known) -> str:
    return r.brief if r.person_id == r.made_by else f"For {known.names.get(r.person_id, 'someone else')}: {r.brief}"


def _when(r: Reminder, zone: ZoneInfo) -> str:
    parts = [_moment(r.due_at, zone)]
    if r.repeat is not None:
        parts.append(_repeat(r.repeat))
    if r.ends_at is not None:
        parts.append(f"checking until {_moment(r.ends_at, zone)}")
    return ", ".join(parts)


def _moment(at: datetime, zone: ZoneInfo) -> str:
    local = at.astimezone(zone)
    return f"{_day(local.date())}, {local:%H:%M}"


def _day(day: date) -> str:
    return f"{day:%a} {day.day} {day:%b %Y}"


def _repeat(repeat: Repeat) -> str:
    unit = _UNIT[repeat.freq]
    text = f"every {unit}" if repeat.every == 1 else f"every {repeat.every} {unit}s"
    if repeat.weekdays:
        nth = "" if repeat.nth is None else f"the {_NTH[repeat.nth]} "
        text += f" on {nth}{', '.join(_DAYS[d] for d in repeat.weekdays)}"
    return text if repeat.until is None else f"{text} until {_day(repeat.until)}"


def _uses(r: Reminder) -> str:
    method = "" if r.method is None else f" · Method: {r.method}"
    return method + (f" · May use: {', '.join(t.replace('_', ' ') for t in r.tools)}" if r.tools else "")


def _watch(w: WatchSchedule) -> str:
    text = f"Watch {w.reminder.brief}" + (f" for {_condition(w.when)}" if w.when is not None else "")
    if w.brief is not None:
        text += f": {w.brief}"
    ends = [*([f"until {_condition(w.until)}"] if w.until is not None else []),
            *([f"for {w.hours:g} hours"] if w.hours is not None else []), *(["every time"] if w.standing else [])]
    method = "" if w.method is None else f" · Method: {w.method}"
    return text + (f" ({', '.join(ends)})" if ends else "") + method + _uses(w.reminder)


def _condition(c: Condition) -> str:
    return ", or ".join(" and ".join(all_of) for all_of in watch_conditions.say(c))
