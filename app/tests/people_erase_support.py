"""The erasure's tests share this: rows in every table that refers to a person, each marked at insertion with what erasing
them does to it (`people_erase_rows_support`; their talk is `people_erase_talk_support`), and a database that fails at a
chosen connection."""

import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any, Literal

import psycopg
from ashley.db.database import Database, DatabaseUnavailable, Probe
from ashley.db.pool import PoolDatabase
from people_erase_rows_support import Row, Seeds
from people_erase_talk_support import Said, talk
from psycopg import AsyncConnection

def seed(seeds: Seeds, household: int, person: int, other: int, one_each: bool) -> None:
    """One of everything that names `person`, beside what `other` of the same household has with them. `one_each` adds what
    a household has only one of."""
    device = seeds.put("devices", household_id=household, name=f"d{person}", place="den", audience="present",
                       medium="spoken", kind="chat", token_sha256=bytes([person]) * 32)["id"]
    _signed_in(seeds, household, person, device)
    said = talk(seeds, household, person, other, device)
    _work(seeds, household, person, said)
    _wakes(seeds, household, person, other, device)
    _acts(seeds, household, person, other, said.private)
    _connections(seeds, household, person)
    _shared(seeds, household, person)
    if one_each:
        seeds.put("household_voices", household_id=household, provider="p", voice_id="v", name="n", person_id=person)


def _signed_in(seeds: Seeds, household: int, person: int, device: int) -> None:
    whose = {"household_id": household, "person_id": person}
    key = bytes([person]) * 32
    _accounts(seeds, household, person)
    seeds.put("link_pending", person, **whose, state_sha256=key, verifier="v")
    seeds.put("connect_pending", person, **whose, state_sha256=key, kind="google", label="", holder="person", verifier=b"v")
    seeds.put("person_requests", person, **whose, window_start="2026-01-01T00:00Z", requests=1)
    seeds.put("push_subscriptions", person, **whose, endpoint=f"https://push.test/{person}", p256dh="k", auth="a")
    seeds.put("live_screens", person, **whose)
    seeds.put("voiceprints", person, **whose, model="m", vector="[1,2]", device_id=device)
    seeds.put("voice_enrolments", person, **whose, device_id=device, remaining=1, until="2026-01-01T00:00Z")


def _accounts(seeds: Seeds, household: int, person: int) -> None:
    """Two more accounts of theirs, one with a session, and the sign-ins refused before each was mapped. Beside them, rows
    of nobody's: one under another system with the same id, and one giving the username theirs did."""
    accounts = [seeds.put("accounts", person, household_id=household, person_id=person, system=system,
                          external_id=f"{system}-{person}", handle=f"h{person}") for system in ("discord", "oidc")]
    seeds.put("sessions", person, household_id=household, account_id=accounts[0]["id"], token_sha256=bytes([person]) * 32,
              expires_at="2027-01-01T00:00Z")
    refused(seeds, person, "discord", f"discord-{person}", f"u{person}")
    refused(seeds, person, "oidc", f"oidc-{person}", f"u{person}", dismissed_at="2026-01-01T00:00Z")
    refused(seeds, None, "other", f"oidc-{person}", f"u{person}")
    refused(seeds, None, "oidc", f"stranger-{person}", f"u{person}")


def refused(seeds: Seeds, erased_with: int | None, system: str, external_id: str, username: str, **more: object) -> None:
    seeds.put("signin_unmapped", erased_with, system=system, external_id=external_id, username=username, **more)


def _work(seeds: Seeds, household: int, person: int, said: Said) -> None:
    """What hangs on a turn that goes with them, and the same on one that stays."""
    seeds.put("voice_focus", person, household_id=household, person_id=person, bench_id=said.bench)
    for turn in (said.private, said.shared):
        on = {"household_id": household, "conversation_id": turn["conversation_id"], "turn_id": turn["id"]}
        seeds.put("errands", person, **on, asker_id=person, source="s", state="due", visibility=turn["visibility"])
        job = seeds.put("bench_jobs", person, **on, person_id=person, bench_id=said.bench, group_id=1, worker="agent",
                        title="t", brief="b", state="due", pieces="[]", made=[], piece_id=1)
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
    seeds.put("outside_actions", None, **act, person_id=person, visibility="shared")
    seeds.put("outside_actions", other, **act, person_id=other, undo_kind="k", undo_ref="r", undone_at="2026-01-01T00:00Z",
              undone_by=person, undone_how="undone")
    seeds.put("kept_quiet", person, **on, person_id=person, why="said_none", at="2026-01-01T00:00Z")
    seeds.put("kept_quiet", **on, why="said_none", at="2026-01-01T00:00Z")


def _connections(seeds: Seeds, household: int, person: int) -> None:
    """A connection of theirs and one they gave the household, each with everything that hangs on it; and their own trust."""
    trust: list[tuple[str, int, int | None]] = [("person_id", person, person)]
    for name, whose in (("own", person), ("house", None)):
        within: Row = {"household_id": household, "connection_id": seeds.put(
            "connections", whose, household_id=household, kind="google", base_url="https://box.test", secret=b"x",
            added_by=person, person_id=whose, label=f"{name}{person}")["id"]}
        trust.append(("connection_id", within["connection_id"], whose))
        for ref, shared in (("kept", whose is None), ("shared", True)):
            seeds.put("connection_resources", whose, **within, ref=ref, kind="mailbox", name="n", shared=shared)
        seeds.put("connection_settings", whose, **within, values="{}", version=1, updated_by=person,
                  updated_at="2026-01-01T00:00Z")
        seeds.put("connection_settings_log", whose, **within, changed_by=person, key="k", before='"b"', after='"a"')
        seeds.put("proton_bridge_accounts", whose, **within, proton_user_id=f"{name}{person}", state="connected", addresses=[],
                  synced_epoch=0)
    for column, holder, goes in trust:
        scope = {"household_id": household, column: holder}
        seeds.put("trust_settings", goes, **scope, kind="house", value="act")
        seeds.put("trust_revisions", goes, **scope, version=1)
        seeds.put("trust_settings_log", goes, **scope, kind="house", after="act", changed_by=person)


def _shared(seeds: Seeds, household: int, person: int) -> None:
    """What they set for the household."""
    seeds.put("household_routes", household_id=household, task=f"t{person}", provider="p", model="m", person_id=person)
    seeds.put("provider_budgets", household_id=household, provider=f"p{person}", monthly_usd=1, person_id=person)
    seeds.put("household_lexicon", household_id=household, real=f"r{person}", spoken="s", updated_by=person,
              updated_at="2026-01-01T00:00Z")
    seeds.put("model_catalogue_overrides", provider="p", model="m", field=f"f{person}", value="1", person_id=person)
    seeds.put("model_catalogue_provider_overrides", provider="p", field=f"f{person}", value="1", person_id=person)
    seeds.put("people", household_id=household, name="Past", removed_at="2026-01-01T00:00Z", removed_by=person)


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
