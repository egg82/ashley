"""Wakes in Postgres, table `wakes`: a row per house wake and per reminder occurrence, its `kind` saying which."""

import hashlib
import re
from dataclasses import asdict
from datetime import datetime
from typing import Any, LiteralString, get_args

import psycopg
from psycopg.types.json import Jsonb

from ..db.database import Database, DatabaseUnavailable
from ..db.removed import not_removed
from .deposit_rule import from_json as rule_from_json
from .deposit_rule import landed_from_json
from .asked import from_json as from_asked
from .assumed import checked as assumed_checked
from .assumed import from_json as from_assumed
from .assumed import to_json as assumed_json
from .repeat import from_json, to_json
from ..conversations.quiet import QUIET
from .wake_records import FilamentOut
from .wakes import (MAX_BRIEF, MAX_TOOLS, Check, Delivery, DetectionWake, Due, Outcome, Received, Reminder, Route, SaidBefore,
                    Scheduled, Wake, Wakes, WakesUnavailable, WatchWake, stored_route)

_DUE = ("SELECT id, kind, household_id, event_id, event, who, what, at, person_id, made_by, brief, due_at, repeat, "
        "extract(epoch FROM clock_timestamp() - due_at), landed, route, tools, watch_id, changes, taint, made_conversation_id, made_turn_id, route_device_id, ends_at, plan, method FROM wakes "
        "WHERE settled_at IS NULL AND trigger = 'time' "
        "AND due_at <= now() ORDER BY due_at, id LIMIT %s")
_REMINDER: LiteralString = (
    "SELECT id, household_id, person_id, made_by, brief, due_at, repeat, deposit_rule, CASE WHEN settled_at IS NULL THEN 'scheduled' "
    "WHEN delivery = 'sending' THEN 'sending' WHEN delivery = 'undelivered' THEN 'undelivered' ELSE 'failed' END, "
    "route, tools, taint, made_conversation_id, made_turn_id, route_device_id, ends_at, plan, method, first_check, assumed FROM wakes ")
_CHECKS: LiteralString = (
    "SELECT id, household_id, person_id, made_by, brief, due_at, repeat, route, tools, taint, made_conversation_id, "
    "made_turn_id, route_device_id, ends_at, plan, outcome, delivery, assumed, assumed_confirmed_at, asked FROM wakes WHERE household_id = %s AND "
    "kind = 'reminder' AND person_id = %s AND first_check = %s AND ends_at IS NOT NULL ORDER BY id")
_LISTED: LiteralString = (
    "kind = 'reminder' AND dismissed_at IS NULL AND (settled_at IS NULL OR delivery IN ('sending', 'undelivered') "
    "OR outcome IN ('failed', 'no_person'))")
"""A reminder its person still needs to see: still to fire, fired and not delivered, or failed, and not dismissed."""
_SETTLED: LiteralString = (
    "settled_at = now(), outcome = %(outcome)s, "
    "delivery = CASE WHEN (kind = 'reminder' AND route NOT IN ('quiet', 'next_reply') OR kind = 'house' AND route_device_id IS NOT NULL) "
    "AND %(outcome)s = 'turn' THEN 'sending' END")
_SETTLE_AND_NEXT = (
    "WITH s AS (UPDATE wakes SET " + _SETTLED + " WHERE id = %(id)s AND settled_at IS NULL "
    "RETURNING household_id, kind, person_id, made_by, brief, repeat, route, tools, taint, made_conversation_id, "
    "made_turn_id, route_device_id, method, first_check), "
    "n AS (INSERT INTO wakes (household_id, kind, event_id, event, at, due_at, person_id, made_by, brief, repeat, "
    "route, tools, taint, made_conversation_id, made_turn_id, route_device_id, method, first_check) "
    "SELECT household_id, 'reminder', 'reminder:' || gen_random_uuid(), 'reminder', %(next)s, %(next)s, person_id, "
    "made_by, brief, "
    "repeat, route, tools, taint, made_conversation_id, made_turn_id, route_device_id, method, first_check FROM s WHERE kind = 'reminder' AND repeat IS NOT NULL RETURNING id) "
    "SELECT (SELECT count(*) FROM s), (SELECT count(*) FROM n)")
_FOLLOW_UP = (
    "WITH p AS (SELECT * FROM wakes WHERE id = %(id)s AND household_id = %(household)s AND kind = 'reminder' "
    "AND outcome IS DISTINCT FROM 'cancelled' AND %(due)s <= ends_at) "
    "INSERT INTO wakes (household_id, kind, event_id, event, at, due_at, person_id, made_by, brief, route, tools, taint, "
    "made_conversation_id, made_turn_id, route_device_id, ends_at, plan, follows, first_check, assumed, assumed_confirmed_at) "
    "SELECT household_id, 'reminder', 'reminder:' || gen_random_uuid(), 'reminder', %(due)s, %(due)s, person_id, "
    "made_by, brief, route, tools, taint, made_conversation_id, made_turn_id, route_device_id, ends_at, %(plan)s, id, first_check, "
    "assumed, assumed_confirmed_at "
    "FROM p ON CONFLICT (follows) WHERE follows IS NOT NULL DO UPDATE SET at = EXCLUDED.at, due_at = EXCLUDED.due_at, "
    "plan = EXCLUDED.plan WHERE wakes.settled_at IS NULL RETURNING id")
"""An errand occurrence's next check: stored once per occurrence, then moved while it has not fired."""
_AT_DEVICE: LiteralString = "route IN ('room', 'screen') AND route_device_id IS NOT NULL"
_NEXT_AT: LiteralString = ("CASE WHEN " + _AT_DEVICE + " AND delivery_attempts < %(device_tries)s THEN route "
                           "ELSE 'phone' END")
"""Where a fired reminder's next try is: its room or screen until it has been tried there `device_tries` times."""
_TRY_DUE: LiteralString = (
    "delivery IN ('sending', 'undelivered') AND dismissed_at IS NULL AND " + _NEXT_AT + " = %(at)s AND "
    "(delivery_tried_at IS NULL OR delivery_tried_at <= now() - make_interval(secs => CASE WHEN " + _AT_DEVICE + " AND "
    "delivery_attempts <= %(device_tries)s THEN %(device_retry_s)s ELSE %(retry_s)s END))")
"""A fired reminder due a try `at`: its last try, at a device or the phone, was its own wait ago."""

_HERS: LiteralString = (
    "SELECT max(a.at) FROM wakes o "
    "JOIN turns h ON h.household_id = o.household_id AND h.source = 'wake:' || o.id "
    "JOIN turns a ON a.conversation_id = h.conversation_id AND a.answers = h.id AND a.author = 'ashley' "
    "WHERE o.household_id = w.household_id AND o.kind = 'house' AND o.who = w.who AND o.id <> w.id")
_SAID_BEFORE = (
    "SELECT (SELECT max(t.at) FROM turns t WHERE t.household_id = w.household_id AND t.author = 'person' "
    "AND t.speaker_id = %(person)s "
    "AND NOT EXISTS (SELECT 1 FROM conversations c WHERE c.id = t.conversation_id AND c.eval)), "
    "(" + _HERS + " AND o.event = w.event), "
    "(" + _HERS + " AND a.text <> %(quiet)s) "
    "FROM wakes w WHERE w.id = %(wake)s AND w.kind = 'house'")


def _due(r: tuple[Any, ...]) -> Due:
    wake: Wake | Reminder | WatchWake | DetectionWake
    if r[1] == "reminder":
        wake = _reminder(r[2], r[8], r[9], r[10], r[11], r[12], r[14], r[15], r[16], r[19], r[20], r[21], r[22], r[23],
                         r[24], r[25])
    elif r[1] == "watch":
        wake = WatchWake(int(r[2]), int(r[8]), int(r[17]), "paused" if r[6] == "paused" else "changed", dict(r[18]))
    elif r[1] == "detection":
        known = r[18].get("known")
        printed = r[18].get("print")
        out = r[18].get("runout")
        wake = DetectionWake(int(r[2]), str(r[18]["camera"]), str(r[4]), r[7],
                             None if known is None else tuple(str(k) for k in known),
                             None if printed is None else str(printed),
                             None if out is None else FilamentOut(out["slot"], out["paused"]))
    else:
        wake = Wake(int(r[2]), r[3], r[4], r[5], r[6], r[7])
    return Due(int(r[0]), wake, float(r[13]))


def _reminder(household_id: Any, person_id: Any, made_by: Any, brief: Any, due_at: Any, repeat: Any,
              landed: Any = None, route: Any = "phone", tools: Any = None, taint: Any = None,
              made_conversation: Any = None, made_turn: Any = None, device_id: Any = None, ends_at: Any = None,
              plan: Any = None, method: Any = None, assumed: Any = None) -> Reminder:
    return Reminder(int(household_id), int(person_id), int(made_by), str(brief), due_at,
                    None if repeat is None else from_json(repeat), None if landed is None else landed_from_json(landed),
                    stored_route(route),
                    None if tools is None else tuple(str(t) for t in tools), None if taint is None else str(taint),
                    None if made_turn is None else (int(made_conversation), int(made_turn)),
                    None if device_id is None else int(device_id), ends_at, None if plan is None else str(plan),
                    None if method is None else str(method), from_assumed(assumed))


_OUTCOMES: dict[str, Outcome] = {o: o for o in get_args(Outcome)}


def _outcome(stored: Any) -> Outcome:
    return _OUTCOMES[str(stored)]


def _made_in(reminder: Reminder) -> tuple[int | None, int | None]:
    return (None, None) if reminder.made_in is None else reminder.made_in


def _checked(reminder: Reminder) -> None:
    if not 1 <= len(reminder.brief) <= MAX_BRIEF or "\x00" in reminder.brief:
        raise ValueError(f"a reminder's brief is 1 to {MAX_BRIEF} characters, without a NUL")
    if reminder.tools is not None and len(reminder.tools) > MAX_TOOLS:
        raise ValueError(f"a reminder has at most {MAX_TOOLS} tools")
    if reminder.route == "next_reply" and reminder.ends_at is None:
        raise ValueError("only an errand is held for the next reply")
    if (reminder.route in ("room", "screen")) != (reminder.device_id is not None):
        raise ValueError("a room or screen route names its device, and no other route does")
    if reminder.ends_at is not None and (reminder.repeat is not None or reminder.due_at > reminder.ends_at):
        raise ValueError("an errand never repeats and falls due no later than it ends")
    if reminder.method is not None and (reminder.repeat is None or reminder.ends_at is not None):
        raise ValueError("a standing errand repeats and never ends")
    if reminder.assumed and reminder.ends_at is None:
        raise ValueError("only an open-ended errand carries what she assumed")
    assumed_checked(reminder.assumed)


def _plan_checked(plan: str) -> None:
    if not 1 <= len(plan) <= MAX_BRIEF or "\x00" in plan:
        raise ValueError(f"an errand's plan is 1 to {MAX_BRIEF} characters, without a NUL")


def _tools(reminder: Reminder) -> list[str] | None:
    return None if reminder.tools is None else list(reminder.tools)


def _assumed(reminder: Reminder) -> Jsonb | None:
    return Jsonb(assumed_json(reminder.assumed)) if reminder.assumed else None


def _repeat(reminder: Reminder) -> Jsonb | None:
    return None if reminder.repeat is None else Jsonb(to_json(reminder.repeat))


_CLASS = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


def _detection_id(wake: DetectionWake) -> str:
    return f"detection:{hashlib.sha256(wake.camera_id.encode()).hexdigest()[:24]}:{wake.at.isoformat()}"


class PostgresWakes(Wakes):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def detected(self, wake: DetectionWake) -> Received:
        if _CLASS.match(wake.kind) is None or "\x00" in wake.camera_id or any("\x00" in k for k in wake.known or ()) \
                or "\x00" in (wake.print_name or ""):
            raise ValueError("a detection's class is a lowercase slug and its camera, recordings and print name hold no NUL")
        changes = {"camera": wake.camera_id, **({} if wake.known is None else {"known": list(wake.known)}),
                   **({} if wake.print_name is None else {"print": wake.print_name}),
                   **({} if wake.runout is None else {"runout": asdict(wake.runout)})}
        event_id = _detection_id(wake)
        stored = await self._one(
            "WITH made AS (INSERT INTO wakes (household_id, kind, event_id, event, at, changes) "
            "VALUES (%s, 'detection', %s, %s, %s, %s) ON CONFLICT (household_id, event_id) DO NOTHING RETURNING id) "
            "SELECT id, true FROM made UNION ALL "
            "SELECT id, false FROM wakes WHERE household_id = %s AND event_id = %s AND NOT EXISTS (SELECT 1 FROM made)",
            (wake.household_id, event_id, wake.kind, wake.at, Jsonb(changes), wake.household_id, event_id))
        if stored is None:
            stored = await self._one("SELECT id, false FROM wakes WHERE household_id = %s AND event_id = %s",
                                     (wake.household_id, event_id))
        if stored is None:
            raise WakesUnavailable("the wake was neither stored nor found")
        return Received(int(stored[0]), bool(stored[1]))

    async def receive(self, device_id: int, wake: Wake) -> Received:
        stored = await self._one(
            "WITH made AS (INSERT INTO wakes (household_id, device_id, event_id, event, who, what, at) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (household_id, event_id) DO NOTHING RETURNING id) "
            "SELECT id, true FROM made UNION ALL "
            "SELECT id, false FROM wakes WHERE household_id = %s AND event_id = %s AND NOT EXISTS (SELECT 1 FROM made)",
            (wake.household_id, device_id, wake.event_id, wake.event, wake.who, wake.what, wake.at,
             wake.household_id, wake.event_id))
        if stored is None:
            # A delivery racing this one stored it after this statement's snapshot began.
            stored = await self._one("SELECT id, false FROM wakes WHERE household_id = %s AND event_id = %s",
                                     (wake.household_id, wake.event_id))
        if stored is None:
            raise WakesUnavailable("the wake was neither stored nor found")
        return Received(int(stored[0]), bool(stored[1]))

    async def routed(self, wake_id: int, person_id: int, route: Route, device_id: int) -> None:
        await self._count("UPDATE wakes SET person_id = %s, route = %s, route_device_id = %s "
                          "WHERE id = %s AND kind = 'house' AND settled_at IS NULL",
                          (person_id, route, device_id, wake_id))

    async def schedule(self, reminder: Reminder) -> int:
        _checked(reminder)
        if reminder.landed is not None:
            raise ValueError("a scheduled reminder carries no landed deposit; only Deposits.fire sets one")
        if reminder.plan is not None:
            raise ValueError("only an errand's next check carries a plan")
        made = await self._one(
            "WITH n AS (SELECT nextval(pg_get_serial_sequence('wakes', 'id')) AS id) "
            "INSERT INTO wakes (id, first_check, household_id, kind, event_id, event, at, due_at, person_id, made_by, brief, "
            "repeat, route, tools, taint, made_conversation_id, made_turn_id, route_device_id, ends_at, method, assumed) "
            "OVERRIDING SYSTEM VALUE SELECT n.id, n.id, %s, 'reminder', 'reminder:' || gen_random_uuid(), 'reminder', %s, %s, %s, %s, %s, %s, %s, "
            "%s, %s, %s, %s, %s, %s, %s, %s FROM n RETURNING id",
            (reminder.household_id, reminder.due_at, reminder.due_at, reminder.person_id, reminder.made_by,
             reminder.brief, _repeat(reminder), reminder.route, _tools(reminder), reminder.taint,
             *_made_in(reminder), reminder.device_id, reminder.ends_at, reminder.method,
             _assumed(reminder)))
        if made is None:
            raise WakesUnavailable("the reminder was not stored")
        return int(made[0])

    async def edit(self, household_id: int, person_id: int, wake_id: int, changed: Reminder) -> bool:
        _checked(changed)
        return await self._count(
            "UPDATE wakes SET brief = %s, route = %s, route_device_id = %s, tools = %s, method = %s, taint = COALESCE(%s, taint), "
            "assumed = %s, assumed_confirmed_at = CASE WHEN assumed IS NOT DISTINCT FROM %s::jsonb THEN assumed_confirmed_at END, "
            "made_conversation_id = COALESCE(%s, made_conversation_id), made_turn_id = COALESCE(%s, made_turn_id), "
            "due_at = CASE WHEN trigger = 'event' THEN due_at ELSE %s END, "
            "at = CASE WHEN trigger = 'event' THEN at ELSE %s END, "
            "repeat = CASE WHEN trigger = 'event' THEN NULL ELSE %s::jsonb END "
            "WHERE id = %s AND household_id = %s AND kind = 'reminder' AND settled_at IS NULL "
            "AND (person_id = %s OR made_by = %s)",
            (changed.brief, changed.route, changed.device_id, _tools(changed), changed.method, changed.taint,
             _assumed(changed), _assumed(changed), *_made_in(changed), changed.due_at, changed.due_at, _repeat(changed), wake_id,
             household_id, person_id, person_id)) == 1

    async def follow_up(self, household_id: int, wake_id: int, due_at: datetime, plan: str) -> int | None:
        _plan_checked(plan)
        made = await self._one(_FOLLOW_UP, {"id": wake_id, "household": household_id, "due": due_at, "plan": plan})
        return None if made is None else int(made[0])

    async def due(self, limit: int) -> tuple[Due, ...]:
        return tuple(_due(r) for r in await self._all(_DUE, (limit,)))

    async def settle(self, wake_id: int, outcome: Outcome, next_due: datetime | None = None) -> bool:
        params = {"outcome": outcome, "id": wake_id, "next": next_due}
        if next_due is None:
            return await self._count("UPDATE wakes SET " + _SETTLED + " WHERE id = %(id)s AND settled_at IS NULL",
                                     params) == 1
        counts = await self._one(_SETTLE_AND_NEXT, params)
        return counts is not None and int(counts[0]) == 1

    async def reminders(self, household_id: int, person_id: int) -> tuple[Scheduled, ...]:
        rows = await self._all(_REMINDER + "WHERE household_id = %s AND " + _LISTED + " AND (person_id = %s "
                               "OR made_by = %s) ORDER BY due_at, id", (household_id, person_id, person_id))
        return tuple(Scheduled(int(r[0]), _reminder(*r[1:7], route=r[9], tools=r[10], taint=r[11], made_conversation=r[12],
                                                  made_turn=r[13], device_id=r[14], ends_at=r[15], plan=r[16],
                                                  method=r[17], assumed=r[19]), r[8],
                               None if r[7] is None else rule_from_json(r[7]), None if r[18] is None else int(r[18]))
                     for r in rows)

    async def first_checks(self, household_id: int, wake_ids: tuple[int, ...]) -> dict[int, int]:
        rows = await self._all("SELECT id, first_check FROM wakes WHERE household_id = %s AND kind = 'reminder' "
                               "AND first_check IS NOT NULL AND id = ANY(%s)", (household_id, list(wake_ids)))
        return {int(r[0]): int(r[1]) for r in rows}

    async def errand_checks(self, household_id: int, person_id: int, first_check: int) -> tuple[Check, ...]:
        rows = await self._all(_CHECKS, (household_id, person_id, first_check))
        return tuple(Check(int(r[0]), _reminder(*r[1:7], route=r[7], tools=r[8], taint=r[9], made_conversation=r[10],
                                              made_turn=r[11], device_id=r[12], ends_at=r[13], plan=r[14], assumed=r[17]),
                           None if r[15] is None else _outcome(r[15]), r[16] == "delivered", r[18], from_asked(r[19])) for r in rows)

    async def confirm_assumed(self, household_id: int, person_id: int, first_check: int) -> bool:
        return await self._count(
            "UPDATE wakes SET assumed_confirmed_at = coalesce(assumed_confirmed_at, now()) WHERE household_id = %(h)s "
            "AND kind = 'reminder' AND person_id = %(p)s AND first_check = %(f)s AND ends_at IS NOT NULL "
            "AND assumed = (SELECT l.assumed FROM wakes l WHERE l.household_id = %(h)s AND l.kind = 'reminder' "
            "AND l.first_check = %(f)s ORDER BY l.id DESC LIMIT 1)",
            {"h": household_id, "p": person_id, "f": first_check}) > 0

    async def refire(self, wake_id: int, after_s: float) -> int:
        got = await self._one("UPDATE wakes SET fire_attempts = fire_attempts + 1, due_at = now() + make_interval("
                              "secs => %s) WHERE id = %s AND settled_at IS NULL RETURNING fire_attempts",
                              (after_s, wake_id))
        return 0 if got is None else int(got[0])

    async def undelivered(self, limit: int, retry_s: float, within_s: float, *, at: Route = "phone",
                          device_tries: int = 0, device_retry_s: float = 0.0) -> tuple[Delivery, ...]:
        rows = await self._all(
            "SELECT id, household_id, person_id, delivery_attempts, CASE WHEN %(at)s <> 'phone' THEN route_device_id END "
            "FROM wakes WHERE " + _TRY_DUE + " AND " + not_removed("person_id") + " AND settled_at > now() - make_interval(secs => %(within_s)s) "
            "ORDER BY settled_at, id LIMIT %(limit)s",
            {"at": at, "device_tries": device_tries, "device_retry_s": device_retry_s, "retry_s": retry_s,
             "within_s": within_s, "limit": limit})
        return tuple(Delivery(int(r[0]), int(r[1]), int(r[2]), int(r[3]), None if r[4] is None else int(r[4]))
                     for r in rows)

    async def claim(self, wake_id: int, retry_s: float, *, at: Route = "phone", device_tries: int = 0,
                    device_retry_s: float = 0.0) -> bool:
        return await self._count("UPDATE wakes SET delivery_tried_at = now() WHERE id = %(id)s AND " + _TRY_DUE,
                                 {"at": at, "device_tries": device_tries, "device_retry_s": device_retry_s,
                                  "retry_s": retry_s, "id": wake_id}) == 1

    async def delivered(self, wake_id: int, reached: bool) -> None:
        await self._count("UPDATE wakes SET delivery = %s, delivery_attempts = delivery_attempts + 1, "
                          "delivery_tried_at = now() WHERE id = %s AND delivery IN ('sending', 'undelivered')",
                          ("delivered" if reached else "undelivered", wake_id))

    async def dismiss(self, household_id: int, person_id: int, wake_id: int) -> bool:
        return await self._count(
            "UPDATE wakes SET dismissed_at = now() WHERE id = %s AND household_id = %s AND settled_at IS NOT NULL "
            "AND " + _LISTED + " AND (person_id = %s OR made_by = %s)",
            (wake_id, household_id, person_id, person_id)) == 1

    async def cancel(self, household_id: int, person_id: int, wake_id: int) -> bool:
        return await self._count(
            "UPDATE wakes SET settled_at = now(), outcome = 'cancelled' WHERE id = %s AND household_id = %s "
            "AND kind = 'reminder' AND settled_at IS NULL AND (person_id = %s OR made_by = %s)",
            (wake_id, household_id, person_id, person_id)) == 1

    async def prune(self, older_than_s: float) -> int:
        return await self._count("DELETE FROM wakes WHERE settled_at < now() - make_interval(secs => %s) "
                                 "AND NOT coalesce(" + _LISTED + ", false)", (older_than_s,))

    async def said_before(self, wake_id: int, person_id: int) -> SaidBefore:
        row = await self._one(_SAID_BEFORE, {"wake": wake_id, "person": person_id, "quiet": QUIET})
        return SaidBefore(None, None, None) if row is None else SaidBefore(row[0], row[1], row[2])

    async def _one(self, query: LiteralString, params: tuple[Any, ...] | dict[str, Any]) -> tuple[Any, ...] | None:
        try:
            async with self._database.connection() as conn:
                cur = await conn.execute(query, params)
                return await cur.fetchone()
        except (DatabaseUnavailable, psycopg.Error) as e:
            raise WakesUnavailable("database unavailable") from e

    async def _all(self, query: LiteralString, params: tuple[Any, ...] | dict[str, Any]) -> list[tuple[Any, ...]]:
        try:
            async with self._database.connection() as conn:
                cur = await conn.execute(query, params)
                return await cur.fetchall()
        except (DatabaseUnavailable, psycopg.Error) as e:
            raise WakesUnavailable("database unavailable") from e

    async def _count(self, query: LiteralString, params: tuple[Any, ...] | dict[str, Any]) -> int:
        try:
            async with self._database.connection() as conn:
                cur = await conn.execute(query, params)
                return cur.rowcount
        except (DatabaseUnavailable, psycopg.Error) as e:
            raise WakesUnavailable("database unavailable") from e
