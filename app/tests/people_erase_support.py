"""The erasure's tests share this: rows in every table that refers to a person, each marked at insertion as erased with them
or not, every table read whole, and a database that fails at a chosen connection."""

import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any, Literal

import psycopg
from ashley.db.database import Database, DatabaseUnavailable, Probe
from ashley.db.pool import PoolDatabase
from ashley.people.erase import Erasure
from ashley.people.erase_steps import NOT_BUILT
from ashley.people.references import REFERENCES
from psycopg import AsyncConnection, sql

type Row = dict[str, Any]
type Tables = dict[str, list[str]]
"""Every table's rows as JSON text, sorted."""

BUILT = tuple(r for r in REFERENCES if (r.table, r.column) not in NOT_BUILT)
TABLES = "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"


def text(row: Row) -> str:
    return json.dumps(row, sort_keys=True)


def dump(url: str) -> Tables:
    with psycopg.connect(url) as conn:
        tables: Tables = {str(r[0]): [] for r in conn.execute(TABLES).fetchall()}
        each = (sql.SQL("SELECT {}, to_jsonb(t) FROM {} t").format(sql.Literal(n), sql.Identifier(n)) for n in tables)
        for name, row in conn.execute(sql.SQL(" UNION ALL ").join(each)).fetchall():
            tables[name].append(text(row))
    return {name: sorted(rows) for name, rows in tables.items()}


@dataclass
class Seeds:
    """`gone[person]` is what erasing the person takes, as (table, row), parents first."""

    conn: psycopg.Connection[tuple[Any, ...]]
    gone: dict[int, list[tuple[str, Row]]] = field(default_factory=dict[int, list[tuple[str, Row]]])

    def put(self, table: str, erased_with: int | None = None, **values: object) -> Row:
        made = self.conn.execute(sql.SQL("INSERT INTO {t} ({c}) VALUES ({v}) RETURNING to_jsonb({t}.*)").format(
            t=sql.Identifier(table), c=sql.SQL(", ").join(map(sql.Identifier, values)),
            v=sql.SQL(", ").join([sql.Placeholder()] * len(values))), tuple(values.values())).fetchone()
        assert made is not None
        row: Row = made[0]
        if erased_with is not None:
            self.gone.setdefault(erased_with, []).append((table, row))
        return row


def seed(seeds: Seeds, household: int, person: int, other: int, one_each: bool) -> None:
    """One of everything that names `person`, beside what `other` of the same household has with them. `one_each` adds what
    a household has only one of."""
    device = seeds.put("devices", household_id=household, name=f"d{person}", place="den", audience="present",
                       medium="spoken", kind="chat", token_sha256=bytes([person]) * 32)["id"]
    _signed_in(seeds, household, person, device)
    said, bench = _talk(seeds, household, person)
    _work(seeds, household, person, said, bench)
    _wakes(seeds, household, person, other, device)
    _acts(seeds, household, person, other, said)
    _shared(seeds, household, person, other, bench)
    if one_each:
        seeds.put("household_voices", household_id=household, provider="p", voice_id="v", name="n", person_id=person)


def _signed_in(seeds: Seeds, household: int, person: int, device: int) -> None:
    whose = {"household_id": household, "person_id": person}
    key = bytes([person]) * 32
    seeds.put("link_pending", person, **whose, state_sha256=key, verifier="v")
    seeds.put("connect_pending", person, **whose, state_sha256=key, kind="google", label="", holder="person", verifier=b"v")
    seeds.put("person_requests", person, **whose, window_start="2026-01-01T00:00Z", requests=1)
    seeds.put("push_subscriptions", person, **whose, endpoint=f"https://push.test/{person}", p256dh="k", auth="a")
    seeds.put("live_screens", person, **whose)
    seeds.put("voiceprints", person, **whose, model="m", vector="[1,2]", device_id=device)
    seeds.put("voice_enrolments", person, **whose, device_id=device, remaining=1, until="2026-01-01T00:00Z")


def _talk(seeds: Seeds, household: int, person: int) -> tuple[Row, int]:
    """Their chat, bench and conversation with what hangs on it, none of it erased by a step yet; a turn and the bench."""
    whose = {"household_id": household, "owner_id": person}
    bench = seeds.put("benches", **whose, title="t")["id"]
    chat = seeds.put("chats", **whose, title="t", bench_id=bench)["id"]
    thread = f"person:{person}:web"
    talk = seeds.put("conversations", household_id=household, kind="chat", thread=thread, chat_id=chat)["id"]
    within = {"household_id": household, "conversation_id": talk}
    seeds.put("conversation_participants", **within, person_id=person)
    seeds.put("conversation_threads", **within, thread=thread)
    seeds.put("outbox", **within, thread=thread, medium="text", body="b")
    seeds.put("memory_writes", **within)
    said = seeds.put("turns", **within, author="person", speaker_id=person, owner_id=person, text="x", visibility="private")
    seeds.put("turns", **within, author="person", speaker_id=person, text="x", visibility="shared")
    seeds.put("turns", **within, author="ashley", owner_id=person, text="x", visibility="private",
              shown=json.dumps([{"person": person}]))
    seeds.put("turn_work", **within, said_id=said["id"], holder="h", claimed_until="2026-01-01T00:00Z",
              checkpoint=json.dumps({"person": person}))
    for about, owner, visibility in ((None, person, "private"), (person, None, "shared"), (person, person, "discreet")):
        seeds.put("facts", household_id=household, about_id=about, owner_id=owner, visibility=visibility,
                  visibility_stated=False, kind="other", standing=False, text="x", source_conversation_id=talk,
                  valid_from="2026-01-01T00:00Z")
    seeds.put("bench_commands", household_id=household, bench_id=bench, seq=1, person_id=person, command="{}",
              outcome="accepted", effect="{}")
    seeds.put("automation_shadows", household_id=household, bench_id=bench, install_seq=1, piece_id=1, version=1,
              person_id=person, started_at="2026-01-01T00:00Z", ends_at="2026-01-02T00:00Z")
    return said, bench


def _work(seeds: Seeds, household: int, person: int, said: Row, bench: int) -> None:
    on = {"household_id": household, "conversation_id": said["conversation_id"], "turn_id": said["id"]}
    seeds.put("voice_focus", person, household_id=household, person_id=person, bench_id=bench)
    seeds.put("errands", person, **on, asker_id=person, source="s", state="due", visibility="private")
    job = seeds.put("bench_jobs", person, **on, person_id=person, bench_id=bench, group_id=1, worker="agent", title="t",
                    brief="b", state="due", pieces="[]", made=[], piece_id=1)
    seeds.put("bench_job_looks", person, household_id=household, job_id=job["id"], call_id="c", piece_id=1,
              sha256="a" * 64, media_type="image/png", size=1)


def _wakes(seeds: Seeds, household: int, person: int, other: int, device: int) -> None:
    def wake(name: str, erased_with: int | None = None, **values: object) -> Row:
        return seeds.put("wakes", erased_with, **{
            "household_id": household, "kind": "reminder", "event_id": f"{name}{person}", "event": "e", "at": "2026-01-01T00:00Z",
            "due_at": "2026-01-01T00:00Z", "brief": "b", "route": "phone", **values})
    watch = seeds.put("watches", person, household_id=household, person_id=person, kind="k", target="t", label="l",
                      armed_by="ashley", track=["a"], when_clauses="[]", interval_s=15, expires_at="2026-01-01T00:00Z",
                      state="armed")
    own = wake("own", person, person_id=person, made_by=person)
    seeds.put("balance_lows", person, armed_id=own["id"], household_id=household, low=True, episode=1)
    wake("watch", person, kind="watch", brief=None, person_id=person, watch_id=watch["id"], changes="{}")
    wake("for_them", person_id=person, made_by=other)
    wake("by_them", person_id=other, made_by=person)
    wake("door", kind="house", brief=None, device_id=device)


def _acts(seeds: Seeds, household: int, person: int, other: int, said: Row) -> None:
    on = {"household_id": household, "conversation_id": said["conversation_id"]}
    act = {**on, "turn_id": said["id"], "tool": "t", "summary": "s", "tier": "runs", "decision": "run", "label": "l"}
    seeds.put("remarks", person, household_id=household, source=f"s{person}", person_id=person, settled=True,
              line="l", claimed_at="2026-01-01T00:00Z")
    seeds.put("proposals", person, **on, turn_id=said["id"], made_by=person, topic="house", payload="{}")
    seeds.put("proposals", other, **on, turn_id=said["id"], made_by=other, topic="house", payload=json.dumps({"person": person}))
    seeds.put("outside_actions", person, **act, person_id=person)
    seeds.put("outside_actions", other, **act, person_id=other, undo_kind="k", undo_ref="r", undone_at="2026-01-01T00:00Z",
              undone_by=person, undone_how="undone")
    seeds.put("kept_quiet", person, **on, person_id=person, why="said_none", at="2026-01-01T00:00Z")
    seeds.put("kept_quiet", **on, why="said_none", at="2026-01-01T00:00Z")


def _shared(seeds: Seeds, household: int, person: int, other: int, bench: int) -> None:
    """Their own connection, which no step erases yet, and what they set for the household."""
    connected: Row = {"household_id": household, "kind": "google", "base_url": "https://box.test", "secret": b"x", "added_by": person}
    seeds.put("connections", **connected, person_id=person, label=f"own{person}")
    house = seeds.put("connections", **connected, label=f"house{person}")["id"]
    seeds.put("connection_settings", connection_id=house, household_id=household, values="{}", version=1, updated_by=person,
              updated_at="2026-01-01T00:00Z")
    seeds.put("connection_settings_log", connection_id=house, household_id=household, changed_by=person, key="k")
    whose: tuple[tuple[str, int, int | None], ...] = (("person_id", person, person), ("connection_id", house, None))
    for column, holder, goes in whose:
        trust = {"household_id": household, column: holder}
        seeds.put("trust_settings", goes, **trust, kind="house", value="act")
        seeds.put("trust_revisions", goes, **trust, version=1)
        seeds.put("trust_settings_log", goes, **trust, kind="house", after="act", changed_by=person)
    seeds.put("skill_versions", household_id=household, family="skill", kind=f"k{person}", version=1, body="b", what="w",
              why="w", status="live", base_version=0, bench_id=bench, person_id=person)
    seeds.put("household_routes", household_id=household, task=f"t{person}", provider="p", model="m", person_id=person)
    seeds.put("provider_budgets", household_id=household, provider=f"p{person}", monthly_usd=1, person_id=person)
    seeds.put("household_lexicon", household_id=household, real=f"r{person}", spoken="s", updated_by=person,
              updated_at="2026-01-01T00:00Z")
    seeds.put("model_catalogue_overrides", provider="p", model="m", field=f"f{person}", value="1", person_id=person)
    seeds.put("model_catalogue_provider_overrides", provider="p", field=f"f{person}", value="1", person_id=person)
    seeds.put("people", household_id=household, name="Past", removed_at="2026-01-01T00:00Z", removed_by=person)


def without(before: Tables, gone: list[tuple[str, Row]]) -> Tables:
    """Every table as it was, less the rows `gone`, each of which must have been there."""
    left = {table: list(rows) for table, rows in before.items()}
    for table, row in gone:
        left[table].remove(text(row))
    return left


def put_back(url: str, person: int, gone: list[tuple[str, Row]]) -> None:
    """Undo an erasure, so the next can start from the same rows."""
    with psycopg.connect(url) as conn:
        conn.execute("UPDATE people SET erasing_at = NULL WHERE id = %s", (person,))
        for table, row in gone:
            conn.execute(sql.SQL("INSERT INTO {t} OVERRIDING SYSTEM VALUE SELECT * FROM jsonb_populate_record(NULL::{t}, %s) "
                                 "ON CONFLICT DO NOTHING").format(t=sql.Identifier(table)), (text(row),))


type Failure = Literal["refused", "lost"]
"""`refused`: no connection is given; `lost`: it goes after the last statement, before the commit."""


class Failing(Database):
    """`inner`, failing at its connection number `at`, counted from 1."""

    def __init__(self, inner: Database, at: int, how: Failure) -> None:
        self._inner, self._at, self._how = inner, at, how
        self.asked = 0

    async def open(self) -> None: ...

    async def close(self) -> None: ...

    async def probe(self) -> Probe:
        return await self._inner.probe()

    @asynccontextmanager
    async def connection(self) -> AsyncGenerator[AsyncConnection[tuple[Any, ...]]]:
        self.asked += 1
        fails = self.asked == self._at
        if fails and self._how == "refused":
            raise DatabaseUnavailable("refused")
        async with self._inner.connection() as conn:
            yield conn
            if fails:
                raise psycopg.OperationalError("lost")


@asynccontextmanager
async def opened(url: str) -> AsyncGenerator[Database]:
    database = PoolDatabase(url)
    await database.open()
    try:
        yield database
    finally:
        await database.close()


def erasure(database: Database, keep_days: int) -> Erasure:
    """The erasure over the references that have a step."""
    return Erasure(database, keep_days, BUILT)
