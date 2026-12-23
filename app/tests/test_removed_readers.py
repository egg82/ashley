"""What works without asking `People` finds nothing of a removed person's, over a real database: each reader here finds
their row, stops while `people.removed_at` is set, and finds it again once that alone is cleared."""

import asyncio
import os
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

import pytest
from admin_role_support import Deployment, deployment
from ashley.channels.push.postgres_subscriptions import PostgresSubscriptions
from ashley.channels.push.subscriptions import Browser
from ashley.connections.model import Holder, Listed
from ashley.connections.oauth_postgres import PostgresOAuthConnections
from ashley.connections.postgres import PostgresConnections
from ashley.connections.resources import Use
from ashley.connections.resources_postgres import PostgresConnectionResources
from ashley.connections.sealing import VERSION, Sealer
from ashley.db.pool import PoolDatabase
from ashley.errands.bench_job_model import Worker
from ashley.errands.bench_jobs_postgres import PostgresBenchJobs
from ashley.live.postgres_screens import PostgresScreens
from ashley.mail.proton_bridge_postgres import PostgresProtonBridge
from ashley.memory.model import Asker
from ashley.memory.postgres import PostgresMemory
from ashley.senses.postgres_wakes import PostgresWakes
from ashley.tidy.postgres import PostgresTidy
from ashley.watches.model import Baseline
from ashley.watches.postgres import PostgresWatches
from ashley.workshop import postgres_reactions
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, scalar
from mail_bridge_support import with_proton_kind
from test_watches_postgres import ITEMS, arm_for

pytestmark = pytest.mark.usefixtures("unwired")
SEALER = Sealer({VERSION: os.urandom(32)})
type Probe = Callable[[PoolDatabase], Awaitable[object]]


def removed(url: str, person: int, gone: bool = True) -> None:
    scalar(url, "UPDATE people SET removed_at = CASE WHEN %s THEN now() END WHERE id = %s RETURNING id", (gone, person))


def seen(url: str, probe: Probe) -> bool:
    async def go() -> bool:
        database = PoolDatabase(url)
        await database.open()
        try:
            return bool(await probe(database))
        finally:
            await database.close()
    return asyncio.run(asyncio.wait_for(go(), 25))


def stops_and_comes_back(url: str, person: int, probe: Probe) -> None:
    assert seen(url, probe), "the probe finds the row to begin with"
    removed(url, person)
    assert not seen(url, probe)
    removed(url, person, False)
    assert seen(url, probe), "clearing removed_at is all it takes"


@pytest.fixture
def home(db_url: str) -> Deployment:
    with_proton_kind()
    return deployment(db_url)


def connection(home: Deployment, kind: str, holder: Holder | None = None) -> int:
    """One of `kind` that Ben added, its mailbox shared with the household; its id."""
    made: list[int] = []

    async def add(db: PoolDatabase) -> bool:
        added = await PostgresConnections(db, SEALER).add(home.first, kind, "", "https://box.test", "secret", home.ben, holder)
        await PostgresConnectionResources(db).listed(added.id, home.first, [Listed("ben@box.test", "mailbox", "ben@box.test")])
        made.append(added.id)
        return True
    seen(home.url, add)
    scalar(home.url, "UPDATE connection_resources SET shared = true WHERE connection_id = %s RETURNING connection_id",
           (made[0],))
    return made[0]


def test_a_shared_mailbox_of_theirs_is_nobody_s_to_use(home: Deployment) -> None:
    connection(home, "google")
    for speaker in (home.ana, home.ben, None):
        stops_and_comes_back(home.url, home.ben, lambda db, who=speaker: PostgresConnectionResources(db).usable(
            Use(home.first, who, True), False))


def test_a_removed_speaker_changes_nothing_in_the_household_s_mailbox(home: Deployment) -> None:
    connection(home, "google", "household")
    stops_and_comes_back(home.url, home.ben, lambda db: PostgresConnectionResources(db).usable(
        Use(home.first, home.ben, True), True))


@pytest.mark.parametrize("read", ["listed", "of_everyone", "households", "opened", "oauth", "resources"])
def test_their_connection_is_not_read(home: Deployment, read: str) -> None:
    held = connection(home, "google")
    probes: dict[str, Probe] = {
        "listed": lambda db: PostgresConnections(db, SEALER).of_household(home.first, home.ben),
        "of_everyone": lambda db: PostgresConnections(db, SEALER).of_everyone(home.first),
        "households": lambda db: PostgresConnections(db, SEALER).households_of_kinds(["google"]),
        "opened": lambda db: PostgresConnections(db, SEALER).opened(held, home.first, home.ben),
        "oauth": lambda db: PostgresOAuthConnections(PostgresConnections(db, SEALER), db, SEALER).state(held, home.first, home.ben),
        "resources": lambda db: PostgresConnectionResources(db).of_household(home.first, home.ben)}
    stops_and_comes_back(home.url, home.ben, probes[read])


def test_the_sharing_of_their_mailbox_is_not_changed(home: Deployment) -> None:
    held = connection(home, "google")
    stops_and_comes_back(home.url, home.ben, lambda db: PostgresConnectionResources(db).share(
        held, home.first, home.ben, "ben@box.test", True))


def test_a_connection_they_gave_the_household_stays_the_household_s(home: Deployment) -> None:
    held = connection(home, "google", "household")
    removed(home.url, home.ben)
    assert seen(home.url, lambda db: PostgresConnections(db, SEALER).opened(held, home.first, home.ana))
    assert seen(home.url, lambda db: PostgresConnections(db, SEALER).of_everyone(home.first))
    assert seen(home.url, lambda db: PostgresConnectionResources(db).usable(Use(home.first, home.ana, True), True))


def test_their_proton_account_is_not_listed(home: Deployment) -> None:
    held = connection(home, "proton")
    assert seen(home.url, lambda db: PostgresProtonBridge(db, SEALER).add_account(held, "proton-ben", ("ben@box.test",)))
    stops_and_comes_back(home.url, home.ben, lambda db: PostgresProtonBridge(db, SEALER).accounts())


def test_their_watch_is_not_due(home: Deployment) -> None:
    assert seen(home.url, lambda db: PostgresWatches(db).arm(arm_for(home.first, home.ben)))
    stops_and_comes_back(home.url, home.ben, lambda db: PostgresWatches(db).due(10))


def test_a_check_begun_before_they_were_removed_stores_nothing(home: Deployment) -> None:
    async def armed(db: PoolDatabase) -> int:
        return (await PostgresWatches(db).arm(arm_for(home.first, home.ben))).id
    assert seen(home.url, armed)
    watch = int(scalar(home.url, "SELECT id FROM watches"))
    removed(home.url, home.ben)
    assert not seen(home.url, lambda db: PostgresWatches(db).record(watch, 0, Baseline(ITEMS)))
    assert scalar(home.url, "SELECT version FROM watches") == 0
    removed(home.url, home.ben, False)
    assert seen(home.url, lambda db: PostgresWatches(db).record(watch, 0, Baseline(ITEMS)))


def test_nothing_is_pushed_to_their_browsers(home: Deployment) -> None:
    async def subscribe(db: PoolDatabase) -> bool:
        await PostgresSubscriptions(db).add(home.first, home.ben, Browser("https://push.test/1", "p", "a"))
        return True
    seen(home.url, subscribe)
    stops_and_comes_back(home.url, home.ben, lambda db: PostgresSubscriptions(db).of(home.first, home.ben))


def test_a_fired_reminder_of_theirs_is_not_tried_again(home: Deployment) -> None:
    scalar(home.url, "INSERT INTO wakes (household_id, kind, event_id, event, at, due_at, person_id, made_by, brief, "
                     "settled_at, outcome, delivery, route) VALUES (%s, 'reminder', 'r1', 'reminder', now(), now(), %s, %s, 'x', now(), "
                     "'turn', 'sending', 'phone') RETURNING id", (home.first, home.ben, home.ben))
    stops_and_comes_back(home.url, home.ben, lambda db: PostgresWakes(db).undelivered(10, 0, 3600))


def test_an_open_page_of_theirs_is_no_screen_and_shows_no_camera(home: Deployment) -> None:
    token = "11111111-1111-4111-8111-111111111111"
    now = datetime.now(UTC)
    scalar(home.url, "INSERT INTO live_screens (household_id, person_id, token, feed_camera, feed_until, feed_at) "
                     "VALUES (%s, %s, %s, 'camera.porch', %s, now()) RETURNING id",
           (home.first, home.ben, token, now + timedelta(hours=1)))
    stops_and_comes_back(home.url, home.ben, lambda db: PostgresScreens(db).open_screens(home.first, 3600))
    stops_and_comes_back(home.url, home.ben, lambda db: PostgresScreens(db).feed_of(token, now, person_id=home.ben))


def bench(home: Deployment) -> int:
    """A bench of Ben's with one note he added; its id."""
    made = int(scalar(home.url, "INSERT INTO benches (household_id, owner_id, title, next_seq) VALUES (%s, %s, 'b', 2) "
                                "RETURNING id", (home.first, home.ben)))
    scalar(home.url, "INSERT INTO bench_commands (bench_id, household_id, seq, person_id, command, outcome, effect) "
                     "VALUES (%s, %s, 1, %s, '{\"type\": \"add\"}', 'accepted', '{\"piece_id\": 1}') RETURNING seq",
           (made, home.first, home.ben))
    return made


def test_she_does_not_react_to_what_they_did_on_a_bench(home: Deployment) -> None:
    bench(home)

    async def unseen(db: PoolDatabase) -> object:
        async with db.connection() as conn:
            return await postgres_reactions.unseen(conn, 0, 10, 10, 0)
    stops_and_comes_back(home.url, home.ben, unseen)


def test_the_tidy_passes_their_bench_by(home: Deployment) -> None:
    scalar(home.url, "INSERT INTO bench_pieces (bench_id, household_id, piece_id, kind, title, body, version, place_order,  "
                     "place_size, changed_by) VALUES (%s, %s, 1, 'note', 'n', 'x', 1, 0, 'small', 1) RETURNING piece_id", (bench(home), home.first))
    stops_and_comes_back(home.url, home.ben, lambda db: PostgresTidy(db).link_candidates(("note",), 1, 0.0, 0, 10))


def job(home: Deployment, worker: Worker, state: str) -> int:
    said = said_in(home, home.ben)
    return int(scalar(home.url, "INSERT INTO bench_jobs (household_id, person_id, bench_id, conversation_id, turn_id, group_id, "
                                "worker, title, brief, piece_id, state, attempts, claimed_at, created_at, session_id, finished_at) "
                                "SELECT %s, %s, %s, conversation_id, id, 1, %s, 't', 'b', 1, %s, 1, now() - interval '1 day', "
                                "now() - interval '30 days', 's1', CASE WHEN %s = 'done' THEN now() END FROM turns WHERE id = %s RETURNING id",
                      (home.first, home.ben, bench(home), worker, state, state, said)))


def said_in(home: Deployment, *speakers: int | None) -> int:
    """A finished conversation in which each of `speakers` said something; the last turn's id."""
    conversation = scalar(home.url, "INSERT INTO conversations (household_id, kind, last_activity_at) "
                                    "VALUES (%s, 'chat', now() - interval '1 day') RETURNING id", (home.first,))
    return [int(scalar(home.url, "INSERT INTO turns (conversation_id, household_id, author, speaker_id, text, visibility) "
                                 "VALUES (%s, %s, 'person', %s, 'x', 'shared') RETURNING id", (conversation, home.first, who)))
            for who in speakers][-1]


def test_the_runner_finds_no_running_job_of_theirs(home: Deployment) -> None:
    job(home, "agent", "running")
    stops_and_comes_back(home.url, home.ben, lambda db: PostgresBenchJobs(db).active("agent"))
    stops_and_comes_back(home.url, home.ben, lambda db: PostgresBenchJobs(db).unfinished())


def test_no_session_of_theirs_is_closed(home: Deployment) -> None:
    job(home, "claude_code", "done")
    stops_and_comes_back(home.url, home.ben, lambda db: PostgresBenchJobs(db).due_closes())


def test_no_job_of_theirs_is_claimed(home: Deployment) -> None:
    job(home, "agent", "due")
    removed(home.url, home.ben)
    assert not seen(home.url, lambda db: PostgresBenchJobs(db).claim("agent", 600))
    removed(home.url, home.ben, False)
    assert seen(home.url, lambda db: PostgresBenchJobs(db).claim("agent", 600))


@pytest.mark.parametrize("state", ["running", "due"])
def test_the_sweep_leaves_their_jobs_as_they_are(home: Deployment, state: str) -> None:
    """A running one is long past its claim, a due one past its group's time."""
    job(home, "agent", state)

    async def swept(db: PoolDatabase) -> int:
        counts = await PostgresBenchJobs(db).sweep(600)
        return counts.retaken + counts.failed + counts.timed_out
    removed(home.url, home.ben)
    assert not seen(home.url, swept)
    assert scalar(home.url, "SELECT state FROM bench_jobs") == state
    removed(home.url, home.ben, False)
    assert seen(home.url, swept)


def test_no_facts_are_written_from_what_only_they_said(home: Deployment) -> None:
    said_in(home, home.ben)
    stops_and_comes_back(home.url, home.ben, lambda db: PostgresMemory(db).unwritten({"chat": 1.0}, 10, 3))


@pytest.mark.parametrize("other", ["ana", None])
def test_a_conversation_someone_else_spoke_in_is_still_written(home: Deployment, other: str | None) -> None:
    said_in(home, home.ben, home.ana if other else None)
    removed(home.url, home.ben)
    assert seen(home.url, lambda db: PostgresMemory(db).unwritten({"chat": 1.0}, 10, 3))


def test_standing_facts_about_them_leave_the_profile_and_answer_when_asked(home: Deployment) -> None:
    said = said_in(home, home.ben)

    def fact(about: int | None, owner: int | None, text: str) -> int:
        return int(scalar(home.url, "INSERT INTO facts (household_id, about_id, owner_id, visibility, visibility_stated, kind, "
                                    "standing, text, source_conversation_id, source_turn_id, valid_from) SELECT %s, %s, %s, "
                                    "'shared', false, 'other', true, %s, conversation_id, id, now() FROM turns WHERE id = %s "
                                    "RETURNING id", (home.first, about, owner, text, said)))
    theirs = [fact(home.ben, home.ben, "Ben takes oat milk"), fact(home.ben, home.ana, "Ben works nights")]
    kept = [fact(home.ana, home.ana, "Ana takes oat milk"), fact(None, None, "The oat milk is in the pantry")]
    asker = Asker(home.first, home.ana, True, datetime.now(UTC))

    def read(recall: bool) -> set[int]:
        found: set[int] = set()

        async def probe(db: PoolDatabase) -> object:
            memory = PostgresMemory(db)
            got = await (memory.recall(asker, "oat milk nights") if recall else memory.profile(asker))
            found.update(r.fact.id for r in got)
            return True
        seen(home.url, probe)
        return found
    assert (read(False), read(True)) == ({*theirs, *kept}, set())
    removed(home.url, home.ben)
    assert (read(False), read(True)) == (set(kept), set(theirs))
    removed(home.url, home.ben, False)
    assert (read(False), read(True)) == ({*theirs, *kept}, set())
