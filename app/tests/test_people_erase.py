"""`ashley.people.erase` over a migrated database, for the references that have a step: every table is compared whole with
what it held before, less exactly the rows marked as erased when they were made, and with
exactly the columns marked so made null. The person erased has another of their
household and one of another household beside them, each with the same rows."""

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass

import psycopg
import pytest
from admin_role_support import Deployment, deployment, set_admin
from ashley import logs
from ashley.db.database import Database
from ashley.people import admin
from ashley.people.erase import Erasure
from ashley.people import erase_steps
from ashley.people.erase_steps import NAMED, Step
from ashley.people.people import PeopleUnavailable
from ashley.people.postgres import LOCK
from ashley.people.references import REFERENCES, Reference
from contract.conversations_support import blocked_backend, events, holding, scalar
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from people_erase_rows_support import Marks, Seeds, Tables, after, dump, put_back
from people_erase_support import Failing, Failure, erasure, opened, seed
from psycopg import sql
from removal_support import KEEP_DAYS, once

SPLIT = 8
"""How many tests share out the connections of one erasure, each to be lost once."""


@dataclass(frozen=True)
class Home:
    people: Deployment
    before: Tables
    marks: Marks

    @property
    def url(self) -> str:
        return self.people.url

    @property
    def ben(self) -> int:
        return self.people.ben


@pytest.fixture
def home(db_url: str) -> Home:
    """Ben was removed a moment more than the period ago."""
    found = deployment(db_url)
    set_admin(db_url, found.ana)
    with psycopg.connect(db_url) as conn:
        lee = admin.add_person(conn, found.other, "Lee")
        seeds = Seeds(conn)
        seed(seeds, found.first, found.ben, found.cy, one_each=True)
        seed(seeds, found.first, found.cy, found.ben, one_each=False)
        seed(seeds, found.other, found.kim, lee, one_each=True)
    removed(db_url, found.ben, f"{KEEP_DAYS} days")
    return Home(found, dump(db_url), seeds.marks[found.ben])


def removed(url: str, person: int, ago: str) -> None:
    scalar(url, "UPDATE people SET removed_at = now() - %s::interval WHERE id = %s RETURNING id", (ago, person))


def begun(url: str, person: int) -> bool:
    return bool(scalar(url, "SELECT erasing_at IS NOT NULL FROM people WHERE id = %s", (person,)))


def over[T](url: str, call: Callable[[Database], Awaitable[T]]) -> T:
    async def scenario() -> T:
        async with opened(url) as database:
            return await call(database)
    return asyncio.run(asyncio.wait_for(scenario(), 25))


def rows(tables: Tables) -> int:
    return sum(map(len, tables.values()))


def erase(home: Home) -> dict[str, int] | None:
    return over(home.url, lambda database: erasure(database, KEEP_DAYS).erase(home.ben))


def unmarked(url: str, person: int) -> Tables:
    """Every table, with the mark that the person's erasure began taken off."""
    scalar(url, "UPDATE people SET erasing_at = NULL WHERE id = %s RETURNING id", (person,))
    return dump(url)


def names(url: str, r: Reference, person: int) -> bool:
    with psycopg.connect(url) as conn:
        return conn.execute(sql.SQL("SELECT 1 FROM {} WHERE {}::text ~ %s").format(
            sql.Identifier(r.table), sql.Identifier(r.column)), (rf"(^|\D){person}(\D|$)",)).fetchone() is not None


def test_the_rows_name_ben_through_every_reference(home: Home) -> None:
    assert [r for r in REFERENCES if not names(home.url, r, home.ben)] == []
    assert not names(home.url, REFERENCES[0], 999), "the read must be able to find nothing"


def test_exactly_what_was_theirs_goes_and_every_other_row_is_untouched(home: Home) -> None:
    changed = erase(home)
    assert changed is not None and all(changed.values()), changed
    assert begun(home.url, home.ben)
    assert once(home.url, lambda r: r.restore(home.people.first, home.ben, home.people.ana)) == "expired"
    assert unmarked(home.url, home.ben) == after(home.before, home.marks)


def test_rows_taken_one_at_a_time_end_the_same(home: Home) -> None:
    whole = erase(home)
    put_back(home.url, home.ben, home.marks)
    assert dump(home.url) == home.before, "each run must start from the same rows"

    async def one_at_a_time(database: Database) -> int:
        counted = Failing(database, 0, "lost")
        assert await erasure(counted, KEEP_DAYS, 1).erase(home.ben) == whole
        return counted.asked
    assert whole is not None and over(home.url, one_at_a_time) > len(whole) * 2, "a step must have run in batches"
    assert unmarked(home.url, home.ben) == after(home.before, home.marks)


@pytest.mark.parametrize(("how", "first"), [*(("lost", n) for n in range(1, SPLIT + 1)), ("refused", 1)])
def test_interrupted_at_any_batch_and_run_again_it_ends_the_same(home: Home, how: Failure, first: int) -> None:
    """Every transaction, two rows of a batched step each, loses its commit once, in tests that each start again from the
    same rows; a refused connection leaves what a lost commit does."""
    expected = after(home.before, home.marks)

    async def scenario() -> None:
        async with opened(home.url) as database:
            counted = Failing(database, 0, how)
            assert await erasure(counted, KEEP_DAYS, 2).erase(home.ben) is not None
            put_back(home.url, home.ben, home.marks)
            for at in range(first, counted.asked + 1, SPLIT if how == "lost" else counted.asked - 1):
                with pytest.raises(PeopleUnavailable):
                    await erasure(Failing(database, at, how), KEEP_DAYS, 2).erase(home.ben)
                assert begun(home.url, home.ben) is (at > 1)
                assert await erasure(database, KEEP_DAYS, 2).erase(home.ben) is not None
                assert unmarked(home.url, home.ben) == expected, at
                put_back(home.url, home.ben, home.marks)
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
    assert over(home.url, lambda database: erasure(database, KEEP_DAYS).erase(person)) is None
    assert dump(home.url) == before


def test_someone_put_back_while_the_erasure_waits_loses_nothing(home: Home) -> None:
    async def scenario() -> tuple[dict[str, int] | None, Tables]:
        async with opened(home.url) as database, holding(home.url, LOCK, ()) as restoring:
            waiting = asyncio.create_task(erasure(database, KEEP_DAYS).erase(home.ben))
            await blocked_backend(home.url)
            await restoring.execute("UPDATE people SET removed_at = NULL WHERE id = %s", (home.ben,))
            await restoring.commit()
            before = dump(home.url)
            return await waiting, before
    changed, before = asyncio.run(asyncio.wait_for(scenario(), 25))
    assert changed is None
    assert dump(home.url) == before


def test_one_already_begun_is_finished_though_the_period_was_since_made_longer(home: Home) -> None:
    scalar(home.url, "UPDATE people SET erasing_at = now() WHERE id = %s RETURNING id", (home.ben,))
    assert over(home.url, lambda database: erasure(database, KEEP_DAYS * 2).erase(home.ben)) is not None
    assert unmarked(home.url, home.ben) == after(home.before, home.marks)


def test_a_reference_to_clear_is_emptied_and_its_row_stays(home: Home) -> None:
    voice = [Reference("household_voices", "person_id", "key", "clear")]
    changed = over(home.url, lambda database: Erasure(database, KEEP_DAYS, voice).erase(home.ben))
    assert changed == {"household_voices.person_id": 1}
    after = unmarked(home.url, home.ben)
    (was,) = set(home.before["household_voices"]) - set(after["household_voices"])
    assert set(after["household_voices"]) - set(home.before["household_voices"]) == {
        was.replace(f'"person_id": {home.ben}', '"person_id": null')}
    assert {t: r for t, r in after.items() if t != "household_voices"} == {
        t: r for t, r in home.before.items() if t != "household_voices"}


def test_each_run_logs_its_start_and_its_end_in_ids_and_counts(home: Home, capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()

    async def fails(database: Database) -> None:
        with pytest.raises(PeopleUnavailable):
            await erasure(Failing(database, 3, "lost"), KEEP_DAYS).erase(home.ben)
    over(home.url, fails)
    erase(home)
    out = capsys.readouterr().out
    (failed,), (finished,) = events(out, "people.erase_failed"), events(out, "people.erase_finished")
    assert len(events(out, "people.erase_started")) == 2
    assert (failed["person"], failed["done"]) == (str(home.ben), "1")
    assert finished["person"] == str(home.ben) and int(finished["rows"]) > 0
    assert "Ben" not in out
