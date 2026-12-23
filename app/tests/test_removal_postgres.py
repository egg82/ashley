"""`Removal` in Postgres (`ashley.people.postgres_removal`): who may remove and put back whom, two admins removing each
other from two pods, and what the removal ends, row by row, with what must stay beside each."""

import asyncio
from collections.abc import Callable

import psycopg
import pytest
from admin_role_support import Deployment, deployment, session_for, set_admin
from ashley import logs
from ashley.api.chat import thread_of as web_thread
from ashley.channels.chat_turns import thread_of as chat_thread
from ashley.channels.push.later import thread as push_thread
from ashley.channels.wake.speaker import thread as speaker_thread
from ashley.errands.bench_jobs import NewJob
from ashley.people.model import Person
from ashley.people.postgres import LOCK
from ashley.people.removal import Removed
from ashley.signin.model import SignedIn
from ashley.workshop.model import thread_of as bench_thread
from bench_jobs_support import store
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import events, scalar
from removal_support import KEEP_DAYS, column, conversation, once, pod, said, waiting, working

ROUNDS = 6
WAITING = ("SELECT xact_start FROM pg_stat_activity WHERE datname = current_database() AND wait_event_type = 'Lock' "
           "AND wait_event = 'advisory'")


@pytest.fixture
def home(db_url: str) -> Deployment:
    found = deployment(db_url)
    set_admin(db_url, found.ana)
    return found


def out(home: Deployment) -> list[int]:
    return column(home.url, "SELECT id FROM people WHERE removed_at IS NOT NULL ORDER BY id")


def web(person: int) -> str:
    return web_thread(SignedIn(1, Person(person, 1, "x")))


def test_an_admin_removes_and_puts_back_one_of_their_own(home: Deployment) -> None:
    assert once(home.url, lambda r: r.remove(home.first, home.ben, home.ana)) == Removed(())
    assert out(home) == [home.ben]
    assert scalar(home.url, "SELECT removed_by FROM people WHERE id = %s", (home.ben,)) == home.ana
    assert once(home.url, lambda r: r.remove(home.first, home.ben, home.ana)) == "not_found"
    assert once(home.url, lambda r: r.restore(home.first, home.ben, home.ana)) == "restored"
    assert out(home) == []
    assert scalar(home.url, "SELECT count(removed_by) FROM people") == 0


def test_nobody_removes_themselves_or_another_households_person(home: Deployment) -> None:
    assert once(home.url, lambda r: r.remove(home.first, home.ana, home.ana)) == "yourself"
    assert once(home.url, lambda r: r.remove(home.first, home.kim, home.ana)) == "not_found"
    scalar(home.url, "UPDATE people SET removed_at = now() WHERE id = %s RETURNING id", (home.kim,))
    assert once(home.url, lambda r: r.restore(home.first, home.kim, home.ana)) == "not_found"
    assert out(home) == [home.kim]


def test_who_is_not_an_admin_by_then_changes_nothing(home: Deployment) -> None:
    assert once(home.url, lambda r: r.remove(home.first, home.cy, home.ben)) == "not_admin"
    assert once(home.url, lambda r: r.restore(home.first, home.cy, home.ben)) == "not_admin"
    assert out(home) == []


def test_where_the_provider_decides_only_being_removed_stops_the_caller(home: Deployment) -> None:
    assert once(home.url, lambda r: r.remove(home.first, home.cy, home.ben), from_provider=True) == Removed(())
    scalar(home.url, "UPDATE people SET removed_at = now() WHERE id = %s RETURNING id", (home.ben,))
    assert once(home.url, lambda r: r.remove(home.first, home.ana, home.ben), from_provider=True) == "not_admin"
    assert out(home) == [home.ben, home.cy]


@pytest.mark.parametrize("from_provider", [False, True])
def test_two_admins_removing_each_other_at_once_leave_one(home: Deployment, from_provider: bool) -> None:
    set_admin(home.url, home.ben)

    async def scenario() -> None:
        async with pod(home.url, from_provider) as here, pod(home.url, from_provider) as there:
            for _ in range(ROUNDS):
                got = await asyncio.gather(here.remove(home.first, home.ben, home.ana),
                                           there.remove(home.first, home.ana, home.ben))
                assert sorted(str(g) for g in got) == ["Removed(jobs=())", "not_admin"]
                left = out(home)
                assert len(left) == 1
                scalar(home.url, "UPDATE people SET removed_at = NULL, removed_by = NULL WHERE id = %s RETURNING id",
                       (left[0],))
    asyncio.run(asyncio.wait_for(scenario(), 25))


@pytest.mark.parametrize(("ago", "reached", "outcome"), [
    ("29 days 23 hours", None, "restored"), ("30 days", None, "expired"), ("1 hour", "erasing_at", "expired"),
    ("1 hour", "erased_at", "expired")])
def test_putting_back_ends_with_the_period_or_the_erasure(
        home: Deployment, ago: str, reached: str | None, outcome: str) -> None:
    scalar(home.url, "UPDATE people SET removed_at = now() - %s::interval WHERE id = %s RETURNING id", (ago, home.ben))
    if reached is not None:
        scalar(home.url, f"UPDATE people SET {reached} = now() WHERE id = %s RETURNING id", (home.ben,))
    if reached != "erased_at":
        (listed,) = once(home.url, lambda r: r.removed(home.first))
        assert listed.expired is (outcome == "expired")
    assert once(home.url, lambda r: r.restore(home.first, home.ben, home.ana)) == outcome
    assert out(home) == ([] if outcome == "restored" else [home.ben])


@pytest.mark.parametrize("begun", [False, True])
def test_a_restore_that_waits_past_the_deadline_behind_an_erase_step_is_refused(home: Deployment, begun: bool) -> None:
    """The restore's transaction begins before the deadline and waits for the lock. The holder then puts the deadline a
    microsecond after that beginning, so it falls while the restore waits, and marks the erasure begun or does not."""
    scalar(home.url, "UPDATE people SET removed_at = now() - interval '1 day' WHERE id = %s RETURNING id", (home.ben,))

    async def scenario() -> str:
        async with pod(home.url) as removal, await psycopg.AsyncConnection.connect(home.url) as step:
            await step.execute(LOCK)
            restoring = asyncio.create_task(removal.restore(home.first, home.ben, home.ana))
            async with await psycopg.AsyncConnection.connect(home.url, autocommit=True) as looks:
                while (row := await (await looks.execute(WAITING)).fetchone()) is None:
                    await asyncio.sleep(0.01)
            await step.execute("UPDATE people SET erasing_at = CASE WHEN %s THEN clock_timestamp() END, removed_at = "
                               "%s + interval '1 microsecond' - make_interval(days => %s) WHERE id = %s",
                               (begun, row[0], KEEP_DAYS, home.ben))
            await step.commit()
            return await restoring
    assert asyncio.run(asyncio.wait_for(scenario(), 25)) == "expired"
    assert out(home) == [home.ben]


def test_their_sessions_browsers_and_proposals_go_and_others_stay(home: Deployment) -> None:
    for person in (home.ben, home.cy):
        session_for(home.url, person)
        scalar(home.url, "INSERT INTO push_subscriptions (household_id, person_id, endpoint, p256dh, auth) "
                         "VALUES (%s, %s, %s, 'k', 'a') RETURNING id", (home.first, person, f"https://push.test/{person}"))
        scalar(home.url, "INSERT INTO proposals (household_id, made_by, conversation_id, turn_id, topic, payload) "
                         "VALUES (%s, %s, 1, 1, 'house', '{}') RETURNING id", (home.first, person))
    once(home.url, lambda r: r.remove(home.first, home.ben, home.ana))
    assert column(home.url, "SELECT a.person_id FROM sessions s JOIN accounts a ON a.id = s.account_id") == [home.cy]
    assert column(home.url, "SELECT person_id FROM push_subscriptions") == [home.cy]
    assert column(home.url, "SELECT made_by FROM proposals") == [home.cy]


def test_the_work_of_their_turns_goes_as_speaker_or_owner_and_others_stays(home: Deployment) -> None:
    shared = conversation(home.url, home.first)
    spoke, owned = said(home.url, home.first, shared, home.ben), said(home.url, home.first, shared, None, home.ben)
    kept = [said(home.url, home.first, shared, home.cy), said(home.url, home.first, shared, None)]
    for turn in (spoke, owned, *kept):
        working(home.url, home.first, shared, turn)
    once(home.url, lambda r: r.remove(home.first, home.ben, home.ana))
    assert column(home.url, "SELECT said_id FROM turn_work ORDER BY said_id") == kept


def owned_row(home: Deployment, table: str, person: int, number: int) -> None:
    """A chat or bench with the id `number`, so one person's 1 can sit beside another's 12."""
    scalar(home.url, f"INSERT INTO {table} (id, household_id, owner_id, title) OVERRIDING SYSTEM VALUE "
                     "VALUES (%s, %s, %s, 't') RETURNING id", (number, home.first, person))


type Form = Callable[[int], str]
NAMED: dict[str, Form] = {"web": web, "push": push_thread, "speaker": lambda p: speaker_thread(p, "media_player.den")}


@pytest.mark.parametrize("form", sorted(NAMED))
def test_a_reply_waiting_on_a_thread_naming_them_goes_and_a_longer_id_s_stays(home: Deployment, form: str) -> None:
    talk = conversation(home.url, home.first)
    theirs = waiting(home.url, home.first, NAMED[form](home.ben), talk)
    kept = [waiting(home.url, home.first, NAMED[form](p), talk) for p in (home.cy, int(f"{home.ben}2"), int(f"1{home.ben}"))]
    once(home.url, lambda r: r.remove(home.first, home.ben, home.ana))
    assert column(home.url, "SELECT id FROM outbox ORDER BY id") == kept, theirs


@pytest.mark.parametrize(("table", "form"), [("chats", chat_thread), ("benches", bench_thread)])
def test_a_reply_waiting_on_their_chat_or_bench_goes_and_a_longer_id_s_stays(home: Deployment, table: str,
                                                                          form: Form) -> None:
    talk = conversation(home.url, home.first)
    owned_row(home, table, home.ben, 1)
    owned_row(home, table, home.cy, 12)
    waiting(home.url, home.first, form(1), talk)
    kept = waiting(home.url, home.first, form(12), talk)
    once(home.url, lambda r: r.remove(home.first, home.ben, home.ana))
    assert column(home.url, "SELECT id FROM outbox") == [kept]


def test_a_reply_waiting_on_their_discord_dm_goes_and_a_channel_s_and_another_s_dm_stay(home: Deployment) -> None:
    dm, others, channel = (conversation(home.url, home.first) for _ in range(3))
    said(home.url, home.first, dm, home.ben, home.ben)
    said(home.url, home.first, others, home.cy, home.cy)
    said(home.url, home.first, channel, home.ben)
    waiting(home.url, home.first, "discord:501", dm)
    kept = [waiting(home.url, home.first, "discord:502", others), waiting(home.url, home.first, "discord:503", channel)]
    once(home.url, lambda r: r.remove(home.first, home.ben, home.ana))
    assert column(home.url, "SELECT id FROM outbox ORDER BY id") == kept


def test_a_reply_waiting_on_a_shared_device_stays_whoever_asked(home: Deployment) -> None:
    talk = conversation(home.url, home.first)
    said(home.url, home.first, talk, home.ben)
    kept = [waiting(home.url, home.first, t, talk) for t in (f"device:{home.ben}", f"device:{home.ben}:hall")]
    once(home.url, lambda r: r.remove(home.first, home.ben, home.ana))
    assert column(home.url, "SELECT id FROM outbox ORDER BY id") == kept


def test_their_unfinished_jobs_are_cancelled_and_the_log_counts_what_ended(
        home: Deployment, capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()
    owned_row(home, "benches", home.ben, 1)
    owned_row(home, "benches", home.cy, 12)
    talk = conversation(home.url, home.first, "brainstorm")
    turn = said(home.url, home.first, talk, home.ben, home.ben)
    waiting(home.url, home.first, web(home.ben), talk)

    async def started() -> list[int]:
        async with store(home.url) as jobs:
            return [await jobs.start(NewJob(home.first, person, bench, talk, turn, "agent", "t", "brief", (), 1))
                    for person, bench in ((home.ben, 1), (home.ben, 1), (home.cy, 12))]
    ended, open_, other = asyncio.run(started())
    scalar(home.url, "UPDATE bench_jobs SET state = 'done', finished_at = now() WHERE id = %s RETURNING id", (ended,))
    assert once(home.url, lambda r: r.remove(home.first, home.ben, home.ana)) == Removed((open_,))
    states = {i: scalar(home.url, "SELECT state FROM bench_jobs WHERE id = %s", (i,)) for i in (ended, open_, other)}
    assert states == {ended: "done", open_: "cancelled", other: "due"}
    once(home.url, lambda r: r.restore(home.first, home.ben, home.ana))
    logged = capsys.readouterr()
    (removed,) = events(logged.out + logged.err, "people.person_removed")
    assert {k: removed[k] for k in ("person", "by", "sessions", "subscriptions", "proposals", "turns", "messages", "jobs")} == {
        "person": str(home.ben), "by": str(home.ana), "sessions": "0", "subscriptions": "0", "proposals": "0",
        "turns": "0", "messages": "1", "jobs": "1"}
    assert len(events(logged.out + logged.err, "people.person_restored")) == 1
    assert "Ben" not in logged.out + logged.err
