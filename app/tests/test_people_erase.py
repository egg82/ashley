"""`ashley.people.erase` over a migrated database, for the references that have a step: every table is compared whole with
what it held before, less exactly the rows marked as erased when they were made, and with
exactly the columns marked so made null. The person erased has another of their
household and one of another household beside them, each with the same rows."""

import asyncio
import json
from datetime import UTC, datetime

import psycopg
import pytest
from ashley import logs
from ashley.db.database import Database
from ashley.memory.model import Asker
from ashley.memory.postgres import PostgresMemory
from ashley.memory.recall_policy import RecallPolicy
from ashley.people.erase import Erased, Erasure
from ashley.people import erase_steps
from ashley.people.erase_steps import NAMED, Step
from ashley.people.people import PeopleUnavailable
from ashley.people.postgres import LOCK
from ashley.people.references import REFERENCES, Reference
from contract.conversations_support import blocked_backend, events, holding, scalar
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from people_erase_bench_support import OF_BENCH
from people_erase_home_support import Home, erased, over, removed, unmarked
from people_erase_home_support import home as home
from people_erase_rows_support import Tables, after, dump, put_back
from people_erase_support import Failing, Failure, opened
from psycopg import sql
from removal_support import KEEP_DAYS, once

SPLIT = 40
"""How many tests share out the connections of one erasure, each to be lost once."""


def begun(url: str, person: int) -> bool:
    return bool(scalar(url, "SELECT erasing_at IS NOT NULL FROM people WHERE id = %s", (person,)))


def rows(tables: Tables) -> int:
    return sum(map(len, tables.values()))


COVERED = {"voice_focus.person_id", "bench_jobs.person_id"}
"""The plain steps that find nothing, since their rows go by a key with the bench they are on."""


def erase(home: Home) -> Erased | None:
    return over(home.url, lambda database: Erasure(database, KEEP_DAYS).erase(home.ben))


def names(url: str, r: Reference, person: int) -> bool:
    with psycopg.connect(url) as conn:
        return conn.execute(sql.SQL("SELECT 1 FROM {} WHERE {}::text ~ %s").format(
            sql.Identifier(r.table), sql.Identifier(r.column)), (rf"(^|\D){person}(\D|$)",)).fetchone() is not None


def test_the_rows_name_ben_through_every_reference(home: Home) -> None:
    assert [r for r in REFERENCES if not names(home.url, r, home.ben)] == []
    assert not names(home.url, REFERENCES[0], 999), "the read must be able to find nothing"


def test_exactly_what_was_theirs_goes_and_every_other_row_is_untouched(home: Home) -> None:
    done = erase(home)
    assert done is not None and done.finished
    assert {step for step, rows in done.changed.items() if rows == 0} == COVERED
    assert begun(home.url, home.ben) and erased(home.url, home.ben)
    assert once(home.url, lambda r: r.restore(home.people.first, home.ben, home.people.ana)) == "expired"
    assert unmarked(home.url, home.ben) == after(home.before, home.marks)


@pytest.mark.parametrize("ben_first", [True, False])
def test_what_one_erased_person_owned_about_another_goes_when_both_are_erased(home: Home, ben_first: bool) -> None:
    cy = home.people.cy
    removed(home.url, cy, f"{KEEP_DAYS} days")
    first, second = (home.ben, cy) if ben_first else (cy, home.ben)
    between = [("discreet", second), ("members", second), ("shared", second)]

    def of(owner: int) -> list[tuple[str, int]]:
        """The facts `owner` holds about the other, by who may hear them."""
        found = [json.loads(row) for row in dump(home.url)["facts"]]
        return sorted({(f["visibility"], f["about_id"]) for f in found
                       if f["owner_id"] == owner and f["about_id"] not in (None, owner)})
    for person in (first, second):
        over(home.url, lambda database: Erasure(database, KEEP_DAYS).erase(person))
        if person == first:
            assert of(first) == between and of(second) != []
    assert of(first) == of(second) == []
    seeded = after(home.before, home.marks + home.cys)["facts"]
    assert dump(home.url)["facts"] == [f for f in seeded if json.loads(f)["about_id"] not in (first, second)]


def heard(home: Home) -> dict[tuple[int | None, bool], dict[int, bool]]:
    """What each of the household still there, and a voice nobody knows, is given of its facts, and whether unasked."""
    async def read(database: Database) -> dict[tuple[int | None, bool], dict[int, bool]]:
        memory = PostgresMemory(database, RecallPolicy(1000, 0))
        return {(who, alone): {r.fact.id: r.may_volunteer for r in await memory.recall(
            Asker(home.people.first, who, alone, datetime.now(UTC)), "x")}
            for who in (None, home.people.ana, home.people.cy) for alone in (True, False)}
    return over(home.url, read)


def test_what_stays_of_their_facts_is_heard_by_nobody_new(home: Home) -> None:
    before = heard(home)
    erase(home)
    stayed = heard(home)
    left = {json.loads(row)["id"] for row in dump(home.url)["facts"]}
    assert before[home.people.cy, True] and before[None, True] != before[home.people.ana, True]
    assert stayed == {who: {i: unasked for i, unasked in facts.items() if i in left} for who, facts in before.items()}


def test_rows_taken_one_at_a_time_end_the_same(home: Home) -> None:
    whole = erase(home)
    put_back(home.url, home.marks)
    assert dump(home.url) == home.before, "each run must start from the same rows"

    async def one_at_a_time(database: Database) -> int:
        counted = Failing(database, 0, "lost")
        assert await Erasure(counted, KEEP_DAYS, batch=1).erase(home.ben) == whole
        return counted.asked
    assert whole is not None and over(home.url, one_at_a_time) > len(whole.changed) * 2, "a step must have run in batches"
    assert unmarked(home.url, home.ben) == after(home.before, home.marks)


@pytest.mark.parametrize(("how", "first"), [*(("lost", n) for n in range(1, SPLIT + 1)), ("refused", 1)])
def test_interrupted_at_any_batch_and_run_again_it_ends_the_same(home: Home, how: Failure, first: int) -> None:
    """Every transaction, two rows of a batched step each, loses its commit once, in tests that each start again from the
    same rows; a refused connection leaves what a lost commit does."""
    expected = after(home.before, home.marks)

    async def scenario() -> None:
        async with opened(home.url) as database:
            counted = Failing(database, 0, how)
            assert await Erasure(counted, KEEP_DAYS, batch=2).erase(home.ben) is not None
            put_back(home.url, home.marks)
            for at in range(first, counted.asked + 1, SPLIT if how == "lost" else counted.asked - 1):
                with pytest.raises(PeopleUnavailable):
                    await Erasure(Failing(database, at, how), KEEP_DAYS, batch=2).erase(home.ben)
                assert begun(home.url, home.ben) is (at > 1)
                assert await Erasure(database, KEEP_DAYS, batch=2).erase(home.ben) is not None
                assert unmarked(home.url, home.ben) == expected, at
                put_back(home.url, home.marks)
    asyncio.run(asyncio.wait_for(scenario(), 60))
    assert dump(home.url) == home.before, "each point must start from the same rows"


def swapped(one: str, two: str) -> tuple[Step, ...]:
    at = {step.name: n for n, step in enumerate(NAMED)}
    steps = list(NAMED)
    steps[at[one]], steps[at[two]] = steps[at[two]], steps[at[one]]
    return tuple(steps)


@pytest.mark.parametrize(("reads", "deletes"), [
    ("messages", "turns"), ("threads", "turns"), ("messages", "chats"), ("threads", "chats"), ("turns", "participants")])
def test_a_step_run_after_the_one_that_deletes_what_it_reads_leaves_rows(
        home: Home, monkeypatch: pytest.MonkeyPatch, reads: str, deletes: str) -> None:
    monkeypatch.setattr(erase_steps, "NAMED", swapped(reads, deletes))
    assert erase(home) is not None
    assert rows(unmarked(home.url, home.ben)) > rows(after(home.before, home.marks))


@pytest.mark.parametrize("state", ["a day short", "put back", "erased", "never removed"])
def test_someone_not_due_loses_nothing(home: Home, state: str) -> None:
    person = home.people.cy if state == "never removed" else home.ben
    change = {"a day short": f"removed_at = now() - interval '{KEEP_DAYS - 1} days'", "put back": "removed_at = NULL",
              "erased": "erased_at = now()", "never removed": "removed_at = NULL"}[state]
    scalar(home.url, f"UPDATE people SET {change} WHERE id = %s RETURNING id", (person,))
    before = dump(home.url)
    assert over(home.url, lambda database: Erasure(database, KEEP_DAYS).erase(person)) is None
    assert dump(home.url) == before


def shadow_ended(home: Home, at: str | None) -> int:
    """Set when the shadow run on Ben's bench ended; None leaves it going. Answers the bench."""
    return scalar(home.url, "UPDATE automation_shadows s SET ended_at = %s FROM benches b WHERE b.id = s.bench_id "
                            "AND b.owner_id = %s RETURNING s.bench_id", (at, home.ben))


def on_bench(tables: Tables, bench: int) -> Tables:
    """The rows of `bench` in the tables whose rows are only ever on a bench."""
    return {table: [row for row in tables[table] if json.loads(row).get("bench_id", json.loads(row).get("id")) == bench]
            for table in OF_BENCH}


def test_a_bench_whose_shadow_run_is_going_is_left_whole_and_the_erasure_is_not_finished_until_it_ends(
        home: Home, capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()
    bench = shadow_ended(home, None)
    going = on_bench(dump(home.url), bench)
    assert all(going.values())
    accounts = dump(home.url)["accounts"]
    first = erase(home)
    assert first is not None and not first.finished and first.waiting == {"benches": 1}
    assert first.changed["connections"] > 0, "the steps after it still run"
    assert on_bench(dump(home.url), bench) == going
    assert not erased(home.url, home.ben) and dump(home.url)["accounts"] == accounts
    assert shadow_ended(home, "2026-01-02T00:00Z") == bench
    second = erase(home)
    assert second is not None and second.finished
    assert unmarked(home.url, home.ben) == after(home.before, home.marks)
    out = capsys.readouterr().out
    (waiting,), (finished,) = events(out, "people.erase_waiting"), events(out, "people.erase_finished")
    assert (waiting["left"], finished["left"]) == ("1", "0")


def test_a_shadow_run_that_starts_while_the_bench_is_waited_for_is_not_deleted(home: Home) -> None:
    async def scenario() -> None:
        lock = "SELECT id FROM benches WHERE owner_id = %s ORDER BY id FOR KEY SHARE"
        async with opened(home.url) as database, holding(home.url, lock, (home.ben,)) as starting:
            waiting = asyncio.create_task(Erasure(database, KEEP_DAYS).erase(home.ben))
            await blocked_backend(home.url)
            await starting.execute("UPDATE automation_shadows s SET ended_at = NULL FROM benches b "
                                   "WHERE b.id = s.bench_id AND b.owner_id = %s", (home.ben,))
            await starting.commit()
            with pytest.raises(psycopg.errors.ForeignKeyViolation):
                await waiting
    asyncio.run(asyncio.wait_for(scenario(), 25))
    bench = shadow_ended(home, None)
    assert all(on_bench(dump(home.url), bench).values())
    again = erase(home)
    assert again is not None and again.waiting == {"benches": 1}


def test_a_write_under_way_on_a_bench_is_waited_for_and_goes_with_it(home: Home) -> None:
    async def scenario() -> Erased | None:
        lock = "SELECT id, household_id FROM benches WHERE owner_id = %s ORDER BY id FOR UPDATE"
        async with opened(home.url) as database, holding(home.url, lock, (home.ben,)) as writing:
            waiting = asyncio.create_task(Erasure(database, KEEP_DAYS).erase(home.ben))
            await blocked_backend(home.url)
            await writing.execute("INSERT INTO bench_reactions (bench_id, household_id, to_seq) SELECT id, household_id, 9 "
                                  "FROM benches WHERE owner_id = %s", (home.ben,))
            await writing.commit()
            return await waiting
    done = asyncio.run(asyncio.wait_for(scenario(), 25))
    assert done is not None and done.finished
    assert unmarked(home.url, home.ben) == after(home.before, home.marks)


def test_someone_put_back_while_the_erasure_waits_loses_nothing(home: Home) -> None:
    async def scenario() -> tuple[Erased | None, Tables]:
        async with opened(home.url) as database, holding(home.url, LOCK, ()) as restoring:
            waiting = asyncio.create_task(Erasure(database, KEEP_DAYS).erase(home.ben))
            await blocked_backend(home.url)
            await restoring.execute("UPDATE people SET removed_at = NULL WHERE id = %s", (home.ben,))
            await restoring.commit()
            before = dump(home.url)
            return await waiting, before
    done, before = asyncio.run(asyncio.wait_for(scenario(), 25))
    assert done is None
    assert dump(home.url) == before


def test_one_already_begun_is_finished_though_the_period_was_since_made_longer(home: Home) -> None:
    scalar(home.url, "UPDATE people SET erasing_at = now() WHERE id = %s RETURNING id", (home.ben,))
    assert over(home.url, lambda database: Erasure(database, KEEP_DAYS * 2).erase(home.ben)) is not None
    assert unmarked(home.url, home.ben) == after(home.before, home.marks)


def test_a_reference_to_clear_is_emptied_and_its_row_stays(home: Home) -> None:
    voice = [Reference("household_voices", "person_id", "key", "clear")]
    changed = over(home.url, lambda database: Erasure(database, KEEP_DAYS, voice).erase(home.ben))
    assert changed is not None and set(changed.changed) == {"household_voices.person_id", "accounts"}
    after = unmarked(home.url, home.ben)
    (was,) = set(home.before["household_voices"]) - set(after["household_voices"])
    assert set(after["household_voices"]) - set(home.before["household_voices"]) == {
        was.replace(f'"person_id": {home.ben}', '"person_id": null')}
    assert {t for t, r in after.items() if r != home.before[t]} == {
        "household_voices", "accounts", "sessions", "signin_unmapped", "people"}


def test_each_run_logs_its_start_and_its_end_in_ids_and_counts(home: Home, capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()

    async def fails(database: Database) -> None:
        with pytest.raises(PeopleUnavailable):
            await Erasure(Failing(database, 3, "lost"), KEEP_DAYS).erase(home.ben)
    over(home.url, fails)
    erase(home)
    out = capsys.readouterr().out
    (failed,), (finished,) = events(out, "people.erase_failed"), events(out, "people.erase_finished")
    assert len(events(out, "people.erase_started")) == 2
    assert (failed["person"], failed["done"]) == (str(home.ben), "1")
    assert finished["person"] == str(home.ben) and int(finished["rows"]) > 0
    assert "Ben" not in out
