"""The board's read model on `/api/work`: a person's pending proposals (one item of kind `proposal`, titled from the
payload by code) and live watches (kind `watch`) beside their errands, each with its lane; the proposals read behind it
(`Proposals.of`); what she did on her own for them (kind `action`, lane `on_her_own`, with its cause and undo); and
`DELETE /api/work/watches/{id}`, which ends a person's own live watch and nobody else's."""

import hashlib
import secrets
from collections.abc import Generator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import psycopg
import pytest
from ashley import services
from ashley.api.person import SESSION_COOKIE
from ashley.api.work_models import WorkItem, WorkResponse
from ashley.criteria import condition
from ashley.criteria.condition import Condition
from ashley.criteria.items import ItemPredicate
from ashley.db.pool import PoolDatabase
from ashley.main import create_app
from ashley.people import admin
from ashley.senses.outside_record import DoneAction
from ashley.senses.postgres_outside_record import PostgresOutsideRecord
from ashley.senses.proposal_payloads import HeldCall, HeldCalls, HouseChange, Payload, ReminderChange, ReminderSchedule, encode
from ashley.senses.postgres_proposals import PostgresProposals
from ashley.senses.proposals import Proposals
from ashley.senses.wakes import Reminder
from ashley.home_assistant.change import Change
from ashley.settings import Settings
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, run, scalar
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

PUBLIC = "https://ashley.test"
WHEN: Condition = ((ItemPredicate("changed", field="seq"),),)
CALL = HeldCall("money_note", {"id": 7}, "note the coffee as groceries")
ELSEWHERE = {"origin": "https://elsewhere.test"}


@dataclass(frozen=True)
class World:
    url: str
    home: int
    alana: int
    sam: int
    other_home: int
    stranger: int
    token: str


@pytest.fixture
def world(db_url: str) -> World:
    with psycopg.connect(db_url) as conn:
        home, other = admin.add_household(conn, "home", "America/Denver"), admin.add_household(conn, "away", "America/Denver")
        alana, sam, stranger = (admin.add_person(conn, home, "Alana"), admin.add_person(conn, home, "Sam"),
                                admin.add_person(conn, other, "Pat"))
        account = admin.add_account(conn, alana, "oidc", "sub-alana")
        token = secrets.token_urlsafe(16)
        conn.execute("INSERT INTO sessions (token_sha256, account_id, household_id, expires_at) "
                     "VALUES (%s, %s, %s, now() + interval '1 day')",
                     (hashlib.sha256(token.encode()).digest(), account, home))
    return World(db_url, home, alana, sam, other, stranger, token)


@pytest.fixture
def client(world: World) -> Generator[TestClient]:
    app = create_app(Settings(database_url=world.url, build_version="t", public_url=PUBLIC))
    with TestClient(app, base_url=PUBLIC, follow_redirects=False) as c:
        c.cookies.set(SESSION_COOKIE, world.token, domain="ashley.test")
        yield c


def propose(w: World, who: int, payload: Payload, conversation: int = 3, home: int | None = None,
            age: timedelta = timedelta()) -> int:
    topic, stored = encode(payload)
    return int(scalar(w.url, "INSERT INTO proposals (household_id, made_by, conversation_id, turn_id, topic, payload, created_at) "
                             "VALUES (%s, %s, %s, 5, %s, %s, now() - %s) RETURNING id",
                      (w.home if home is None else home, who, conversation, topic, Jsonb(stored), age)))


def reminder(w: World, who: int, brief: str = "Water the ferns") -> ReminderSchedule:
    return ReminderSchedule(Reminder(w.home, who, who, brief, datetime.now(UTC) + timedelta(days=1), None))


def watch(w: World, who: int, home: int | None = None, target: str = "s1", state: str = "armed") -> int:
    return int(scalar(w.url, "INSERT INTO watches (household_id, person_id, kind, target, label, armed_by, track, when_clauses, "
                             "interval_s, expires_at, state, reason, ended_at) VALUES (%s, %s, 'claude_session', %s, 'the build', "
                             "'ashley', ARRAY['seq'], %s, 15, now() + interval '1 hour', %s, "
                             "CASE %s WHEN 'paused' THEN 'unreachable' WHEN 'ended' THEN 'expired' END, "
                             "CASE WHEN %s = 'ended' THEN now() END) RETURNING id",
                      (w.home if home is None else home, who, target, Jsonb(condition.to_json(WHEN)), state, state, state)))


def listed(client: TestClient) -> list[WorkItem]:
    r = client.get("/api/work")
    assert r.status_code == 200
    return WorkResponse.model_validate(r.json()).entries


def test_a_pending_proposal_waits_on_the_person_titled_from_its_payload(world: World, client: TestClient) -> None:
    held = propose(world, world.alana, HeldCalls((CALL, HeldCall("money_note", {"id": 8}, "tag the rent"))))
    ferns = propose(world, world.alana, reminder(world, world.alana), conversation=4)
    house = propose(world, world.alana, HouseChange(Change("delete", "automation", "a1", {}, ()), "remove the automation Porch"))
    by = {i.id: i for i in listed(client) if i.kind == "proposal"}
    assert {i.id: (i.title, i.lane, i.state, i.can_tap, i.conversation_id) for i in by.values()} == {
        held: ("note the coffee as groceries; tag the rent", "waiting", "waiting_on_you", True, 3),
        ferns: (by[ferns].title, "waiting", "waiting_on_you", True, 4),
        house: ("remove the automation Porch", "waiting", "waiting_on_you", True, 3)}
    assert by[ferns].title.startswith("Water the ferns (")


def test_a_change_to_a_reminder_that_is_gone_is_not_a_tap(world: World, client: TestClient) -> None:
    gone = propose(world, world.alana, ReminderChange(reminder(world, world.alana).reminder, 999_999))
    assert [(i.id, i.can_tap) for i in listed(client)] == [(gone, False)]


def test_only_a_proposal_stored_as_unasked_is_would_like_and_unknown_or_asked_waits(
        world: World, client: TestClient) -> None:
    offered, asked, unknown = (propose(world, world.alana, reminder(world, world.alana), conversation=c) for c in (3, 4, 5))
    scalar(world.url, "UPDATE proposals SET unasked = (id = %s) WHERE id IN (%s, %s) RETURNING 1", (offered, offered, asked))
    assert [(i.id, i.lane, i.state) for i in sorted(listed(client), key=lambda i: i.id)] == [
        (offered, "would_like", "waiting_on_you"), (asked, "waiting", "waiting_on_you"),
        (unknown, "waiting", "waiting_on_you")]


def test_another_persons_another_households_and_a_lapsed_proposal_are_not_listed(world: World, client: TestClient) -> None:
    propose(world, world.sam, HeldCalls((CALL,)))
    propose(world, world.stranger, HeldCalls((CALL,)), home=world.other_home)
    propose(world, world.alana, HeldCalls((CALL,)), home=world.other_home)
    propose(world, world.alana, HeldCalls((CALL,)), age=timedelta(days=30))
    assert listed(client) == []
    mine = propose(world, world.alana, HeldCalls((CALL,)))
    assert [i.id for i in listed(client)] == [mine]


def test_live_watches_are_the_things_she_is_doing_and_ended_or_anothers_are_not(world: World, client: TestClient) -> None:
    armed = watch(world, world.alana)
    paused = watch(world, world.alana, target="s2", state="paused")
    watch(world, world.alana, target="s3", state="ended")
    watch(world, world.sam)
    watch(world, world.stranger, home=world.other_home)
    by = {i.id: i for i in listed(client)}
    assert set(by) == {armed, paused}
    assert (by[armed].kind, by[armed].lane, by[armed].state, by[armed].title) == ("watch", "doing", "running", "the build")
    assert (by[paused].lane, by[paused].state) == ("doing", "stopped")


def test_the_waiting_come_first(world: World, client: TestClient) -> None:
    watch(world, world.alana)
    propose(world, world.alana, HeldCalls((CALL,)))
    assert [i.lane for i in listed(client)] == ["waiting", "doing"]


def test_a_person_ends_their_own_live_watch(world: World, client: TestClient) -> None:
    mine = watch(world, world.alana)
    r = client.delete(f"/api/work/watches/{mine}")
    assert r.status_code == 200 and r.json() == {"id": mine}
    assert scalar(world.url, "SELECT state || ':' || reason FROM watches WHERE id = %s", (mine,)) == "ended:disarmed"
    assert listed(client) == []
    assert client.delete(f"/api/work/watches/{mine}").status_code == 404


def test_nobody_ends_a_watch_that_is_not_theirs_or_is_over(world: World, client: TestClient) -> None:
    sams, strangers = watch(world, world.sam), watch(world, world.stranger, home=world.other_home)
    ended = watch(world, world.alana, target="s9", state="ended")
    for found in (sams, strangers, ended, 99999):
        r = client.delete(f"/api/work/watches/{found}")
        assert r.status_code == 404 and r.json()["code"] == "not_found"
    assert scalar(world.url, "SELECT count(*) FROM watches WHERE state = 'armed'") == 2
    assert client.delete(f"/api/work/watches/{sams}", headers=ELSEWHERE).status_code == 403
    assert client.delete("/api/work/watches/0").status_code == 422
    client.cookies.clear()
    assert client.delete(f"/api/work/watches/{sams}").status_code == 401


def test_a_watch_id_that_is_not_theirs_or_is_over_never_ends_the_live_watch_they_have_on_the_same_target(
        world: World, client: TestClient) -> None:
    mine, sams, over = watch(world, world.alana), watch(world, world.sam), watch(world, world.alana, state="ended")
    assert client.delete(f"/api/work/watches/{sams}").status_code == 404
    assert client.delete(f"/api/work/watches/{over}").status_code == 404
    assert scalar(world.url, "SELECT count(*) FROM watches WHERE state = 'armed'") == 2
    assert client.delete(f"/api/work/watches/{mine}").status_code == 200


def test_the_proposals_read_is_the_persons_own_across_conversations_and_topics_newest_first(world: World) -> None:
    first = propose(world, world.alana, HeldCalls((CALL,)))
    second = propose(world, world.alana, reminder(world, world.alana), conversation=9)
    third = propose(world, world.alana, HouseChange(Change("delete", "automation", "a1", {}, ()), "remove it"), conversation=11)
    propose(world, world.sam, HeldCalls((CALL,)))

    async def go() -> None:
        db = PoolDatabase(world.url, connect_timeout_s=5.0)
        await db.open()
        try:
            found = await PostgresProposals(db).of(world.alana)
            assert [p.id for p in found] == [third, second, first]
            assert [p.conversation_id for p in found] == [11, 9, 3]
            assert isinstance(found[2].payload, HeldCalls) and found[2].payload.calls == (CALL,)
            assert await PostgresProposals(db).of(world.stranger) == ()
        finally:
            await db.close()
    run(go())


def test_the_list_is_all_of_it_or_none_when_proposals_cannot_be_read(world: World, client: TestClient) -> None:
    watch(world, world.alana)
    services.unregister(Proposals)
    assert client.get("/api/work").status_code == 503


def did(w: World, who: int, home: int | None = None, summary: str = "Turned on the porch light",
        days_ago: float = 0.0, cause: tuple[str, int] | None = None, undo: tuple[str, str, str | None] | None = None) -> int:
    kind, cause_id = cause or (None, None)
    undo_kind, ref, within = undo or (None, None, None)
    return int(scalar(w.url, "INSERT INTO outside_actions (household_id, person_id, conversation_id, turn_id, tool, summary, "
                             "tier, decision, at, label, cause_kind, cause_id, undo_kind, undo_ref, undo_within) VALUES "
                             "(%s, %s, 1, 1, 'light', %s, 'runs', 'run', now() - make_interval(secs => %s), 'Did it', "
                             "%s, %s, %s, %s, %s) RETURNING id",
                      (w.home if home is None else home, who, summary, days_ago * 86400, kind, cause_id, undo_kind, ref, within)))


def test_what_she_did_on_her_own_is_its_own_lane_with_its_cause_and_undo_titled_by_code(world: World, client: TestClient) -> None:
    woke = did(world, world.alana, cause=("standing_errand", 55), undo=("todo_remove", "Lemons", "todo.grocery"))
    older = did(world, world.alana, summary="Labelled a message", days_ago=1)
    watch(world, world.alana)
    items = listed(client)
    assert [(i.kind, i.lane) for i in items] == [("watch", "doing"), ("action", "on_her_own"), ("action", "on_her_own")]
    by = {i.id: i for i in items if i.kind == "action"}
    assert (by[woke].title, by[woke].state) == ("Turned on the porch light", "done")
    cause, undo = by[woke].cause, by[woke].undo
    assert cause is not None and (cause.kind, cause.id) == ("standing_errand", 55)
    assert undo is not None and (undo.kind, undo.ref, undo.within) == ("todo_remove", "Lemons", "todo.grocery")
    assert (by[older].cause, by[older].undo) == (None, None)
    assert all(i.cause is None and i.undo is None for i in items if i.kind != "action")


def test_another_persons_or_households_actions_are_not_on_the_board(world: World, client: TestClient) -> None:
    did(world, world.sam)
    did(world, world.stranger, home=world.other_home)
    did(world, world.alana, home=world.other_home)
    assert listed(client) == []
    mine = did(world, world.alana)
    assert [i.id for i in listed(client)] == [mine]


def test_an_action_pruned_past_the_records_keep_leaves_the_board(world: World, client: TestClient) -> None:
    old = did(world, world.alana, days_ago=91)
    assert [i.id for i in listed(client)] == [old], "nothing prunes until the next write: control"

    async def write() -> None:
        db = PoolDatabase(world.url, connect_timeout_s=5.0)
        await db.open()
        try:
            await PostgresOutsideRecord(db, 90 * 86400.0, 7 * 86400.0, 7 * 86400.0).done(DoneAction(
                world.home, world.alana, 1, 2, "light", "Turned off the porch light", "runs", None, None,
                datetime.now(UTC), "Did it"))
        finally:
            await db.close()
    run(write())
    assert [i.title for i in listed(client)] == ["Turned off the porch light"]
