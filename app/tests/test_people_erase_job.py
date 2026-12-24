"""`ashley.people.erase_job` over a migrated database: who a tick erases, that one who fails or is not finished holds up
nobody, and what it logs of a wait that has gone on too long."""

import asyncio

import psycopg
import pytest
from ashley import logs
from ashley.db.database import Database
from ashley.people import erase_job
from ashley.people.erase import Erasure
from ashley.people.postgres import LOCK
from contract.conversations_support import blocked_backend, events, holding, scalar
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from people_erase_home_support import Home, erased, over, removed, unmarked
from people_erase_home_support import home as home
from people_erase_rows_support import after, dump
from people_erase_support import opened
from psycopg import sql
from removal_support import KEEP_DAYS, once

NEVER = 10.0**9
"""A wait to warn after that no test's erasure reaches."""


@pytest.fixture
def two(home: Home) -> Home:
    """Kim, of the other household, is due too, after Ben; nobody else is."""
    scalar(home.url, "UPDATE people SET erased_at = now() WHERE name = 'Past' RETURNING id")
    removed(home.url, home.people.kim, f"{KEEP_DAYS} days")
    before = dump(home.url)
    kim = scalar(home.url, "SELECT to_jsonb(t) FROM people t WHERE id = %s", (home.people.kim,))
    home.kims.ends.append(kim)
    return Home(home.people, before, home.marks, home.kims, home.cys)


def tick(home: Home, warn_after_s: float = NEVER) -> None:
    over(home.url, lambda database: erase_job.tick(Erasure(database, KEEP_DAYS), warn_after_s))


def refuse_facts(url: str, person: int) -> None:
    """The database refuses, with an error of its own, the first step of `person`'s erasure."""
    with psycopg.connect(url) as conn:
        conn.execute(sql.SQL("""CREATE FUNCTION refuse() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
            IF OLD.about_id = {} THEN RAISE foreign_key_violation; END IF; RETURN OLD; END $$""").format(sql.Literal(person)))
        conn.execute("CREATE TRIGGER refuse BEFORE DELETE ON facts FOR EACH ROW EXECUTE FUNCTION refuse()")


def allow_facts(url: str) -> None:
    with psycopg.connect(url) as conn:
        conn.execute("DROP TRIGGER refuse ON facts")


def test_one_who_fails_does_not_hold_up_the_next_and_is_taken_again(two: Home, capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()
    refuse_facts(two.url, two.ben)
    tick(two)
    assert erased(two.url, two.people.kim) and not erased(two.url, two.ben)
    out = capsys.readouterr().out
    (done,) = events(out, "people.erase_tick_finished")
    assert (done["due"], done["finished"], done["failed"]) == ("2", "1", "1")
    assert events(out, "people.erase_overdue") == []
    allow_facts(two.url)
    tick(two)
    capsys.readouterr()
    tick(two)
    (idle,) = events(capsys.readouterr().out, "people.erase_tick_finished")
    assert idle["due"] == "0"
    assert unmarked(two.url, two.ben, two.people.kim) == after(two.before, two.marks + two.kims)


def test_a_run_that_fails_too_long_is_warned_of_with_the_step(two: Home, capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()
    refuse_facts(two.url, two.ben)
    tick(two, 0)
    (late,) = events(capsys.readouterr().out, "people.erase_overdue")
    assert (late["level"], late["person"], late["step"], late["rows"]) == ("warning", str(two.ben), "facts", "0")
    assert int(late["unfinished_s"]) >= 0 and "left" not in late


@pytest.mark.parametrize(("began", "warned"), [("1 hour", False), ("3 days", True)])
def test_a_wait_is_warned_of_once_it_has_gone_on_too_long(
        home: Home, capsys: pytest.CaptureFixture[str], began: str, warned: bool) -> None:
    logs.setup()
    scalar(home.url, "UPDATE people SET erased_at = now() WHERE name = 'Past' RETURNING id")
    scalar(home.url, "UPDATE automation_shadows SET ended_at = NULL RETURNING bench_id")
    scalar(home.url, "UPDATE people SET erasing_at = now() - %s::interval WHERE id = %s RETURNING id", (began, home.ben))
    tick(home, 172800)
    out = capsys.readouterr().out
    assert not erased(home.url, home.ben)
    assert [(e["person"], e["step"], e["left"]) for e in events(out, "people.erase_overdue")] == (
        [(str(home.ben), "benches", "1")] if warned else [])
    assert events(out, "people.erase_tick_finished")[0]["waiting"] == "1"


def test_two_pods_at_once_erase_each_person_once(two: Home, capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()

    async def scenario() -> None:
        async with opened(two.url) as one, opened(two.url) as other:
            async with holding(two.url, LOCK, ()) as held:
                async def pod(database: Database) -> None:
                    await erase_job.tick(Erasure(database, KEEP_DAYS), NEVER)
                both = asyncio.gather(pod(one), pod(other))
                await blocked_backend(two.url)
                await held.commit()
            await both
    asyncio.run(asyncio.wait_for(scenario(), 25))
    out = capsys.readouterr().out
    assert sorted(e["person"] for e in events(out, "people.erase_finished")) == sorted(map(str, (two.ben, two.people.kim)))
    assert unmarked(two.url, two.ben, two.people.kim) == after(two.before, two.marks + two.kims)


def test_one_put_back_after_the_tick_found_them_due_loses_nothing(
        two: Home, capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()

    async def scenario() -> None:
        async with opened(two.url) as database, holding(two.url, LOCK, ()) as restoring:
            ticking = asyncio.create_task(erase_job.tick(Erasure(database, KEEP_DAYS), NEVER))
            await blocked_backend(two.url)
            await restoring.execute("UPDATE people SET removed_at = NULL WHERE id = %s", (two.ben,))
            await restoring.commit()
            await ticking
    asyncio.run(asyncio.wait_for(scenario(), 25))
    (done,) = events(capsys.readouterr().out, "people.erase_tick_finished")
    assert (done["due"], done["finished"], done["not_due"], done["failed"]) == ("2", "1", "1", "0")
    assert not erased(two.url, two.ben)
    kim = unmarked(two.url, two.people.kim)
    scalar(two.url, "UPDATE people SET removed_at = now() - %s::interval WHERE id = %s RETURNING id",
           (f"{KEEP_DAYS} days", two.ben))
    expected = after(two.before, two.kims)
    assert {t: r for t, r in kim.items() if t != "people"} == {t: r for t, r in expected.items() if t != "people"}


def test_one_begun_cannot_be_put_back_and_the_next_tick_finishes_them(two: Home) -> None:
    scalar(two.url, "UPDATE automation_shadows SET ended_at = NULL RETURNING bench_id")
    tick(two)
    assert not erased(two.url, two.ben)
    assert once(two.url, lambda r: r.restore(two.people.first, two.ben, two.people.ana)) == "expired"
    scalar(two.url, "UPDATE automation_shadows SET ended_at = '2026-01-02T00:00Z' RETURNING bench_id")
    tick(two)
    assert erased(two.url, two.ben)
