"""VoiceFocus in Postgres: a focus is one bench per person, renewed each time it is read, gone after the quiet time,
once its bench closes or when ended; only the person's own bench takes it; an unreachable database raises; the Null
Object holds no focus; the tunables file is checked."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import psycopg
import pytest
from ashley.db.pool import PoolDatabase
from ashley.workshop.model import Owner
from ashley.workshop.postgres_voice_focus import PostgresVoiceFocus
from ashley.workshop.voice_focus import NullVoiceFocus, VoiceFocus, VoiceFocusUnavailable, load, parse
from contract.contract_support import down_database, unreachable_conninfo
from contract.conversations_support import db_url as db_url, household, migrated_template as migrated_template, person
from contract.conversations_support import scalar

QUIET_S = 600


def with_focus(url: str, act: Callable[[VoiceFocus], Awaitable[Any]]) -> Any:
    got: list[Any] = []

    async def scenario() -> None:
        database = PoolDatabase(url)
        await database.open()
        try:
            got.append(await act(PostgresVoiceFocus(database, QUIET_S)))
        finally:
            await database.close()

    asyncio.run(scenario())
    return got[0]


def bench(url: str, household_id: int, owner_id: int, closed: bool = False) -> int:
    return int(scalar(url, "INSERT INTO benches (household_id, owner_id, title, closed_at) VALUES (%s, %s, 'b', "
                      + ("now()" if closed else "NULL") + ") RETURNING id", (household_id, owner_id)))


def age(url: str, owner: Owner, seconds: float) -> None:
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("UPDATE voice_focus SET renewed_at = clock_timestamp() - make_interval(secs => %s) "
                     "WHERE household_id = %s AND person_id = %s", (seconds, owner.household_id, owner.person_id))


def rows(url: str) -> int:
    return int(scalar(url, "SELECT count(*) FROM voice_focus"))


@pytest.fixture
def home(db_url: str) -> tuple[Owner, Owner, int, int]:
    """Two people of one household, and a bench of each."""
    h = household(db_url)
    one, two = Owner(h, person(db_url, h, "one")), Owner(h, person(db_url, h, "two"))
    return one, two, bench(db_url, h, one.person_id), bench(db_url, h, two.person_id)


def test_a_held_focus_is_read_back_and_renewed(db_url: str, home: tuple[Owner, Owner, int, int]) -> None:
    one, _, mine, _ = home
    assert with_focus(db_url, lambda f: f.hold(one, mine)) is True
    age(db_url, one, QUIET_S - 5)
    assert with_focus(db_url, lambda f: f.held(one)) == mine
    age_after = scalar(db_url, "SELECT extract(epoch FROM clock_timestamp() - renewed_at) FROM voice_focus")
    assert float(age_after) < 5


def test_a_focus_quiet_for_the_quiet_time_is_gone(db_url: str, home: tuple[Owner, Owner, int, int]) -> None:
    one, _, mine, _ = home
    with_focus(db_url, lambda f: f.hold(one, mine))
    age(db_url, one, QUIET_S + 1)
    assert with_focus(db_url, lambda f: f.held(one)) is None
    assert rows(db_url) == 0


def test_a_focus_on_a_closed_bench_is_gone(db_url: str, home: tuple[Owner, Owner, int, int]) -> None:
    one, _, mine, _ = home
    with_focus(db_url, lambda f: f.hold(one, mine))
    scalar(db_url, "UPDATE benches SET closed_at = now() WHERE id = %s RETURNING id", (mine,))
    assert with_focus(db_url, lambda f: f.held(one)) is None
    assert rows(db_url) == 0


def test_only_the_persons_own_bench_takes_their_focus(db_url: str, home: tuple[Owner, Owner, int, int]) -> None:
    one, _, _, theirs = home
    assert with_focus(db_url, lambda f: f.hold(one, theirs)) is False
    assert with_focus(db_url, lambda f: f.hold(one, theirs + 1000)) is False
    assert rows(db_url) == 0


def test_a_focus_is_the_persons_alone_and_a_new_one_replaces_it(db_url: str,
                                                                home: tuple[Owner, Owner, int, int]) -> None:
    one, two, mine, theirs = home
    other = bench(db_url, one.household_id, one.person_id)
    with_focus(db_url, lambda f: f.hold(one, mine))
    assert with_focus(db_url, lambda f: f.held(two)) is None
    with_focus(db_url, lambda f: f.hold(one, other))
    with_focus(db_url, lambda f: f.hold(two, theirs))
    assert with_focus(db_url, lambda f: f.held(one)) == other and rows(db_url) == 2


def test_a_closed_bench_can_take_a_focus_but_does_not_hold_it(db_url: str,
                                                              home: tuple[Owner, Owner, int, int]) -> None:
    one, *_ = home
    shut = bench(db_url, one.household_id, one.person_id, closed=True)
    assert with_focus(db_url, lambda f: f.hold(one, shut)) is True
    assert with_focus(db_url, lambda f: f.held(one)) is None


def test_ending_says_whether_there_was_a_focus(db_url: str, home: tuple[Owner, Owner, int, int]) -> None:
    one, two, mine, theirs = home
    with_focus(db_url, lambda f: f.hold(one, mine))
    with_focus(db_url, lambda f: f.hold(two, theirs))
    assert with_focus(db_url, lambda f: f.end(one)) is True
    assert with_focus(db_url, lambda f: f.end(one)) is False
    assert with_focus(db_url, lambda f: f.held(one)) is None and with_focus(db_url, lambda f: f.held(two)) == theirs


@pytest.mark.parametrize("act", ["held", "hold", "end"])
def test_an_unreachable_database_raises(act: str) -> None:
    focus = PostgresVoiceFocus(down_database(unreachable_conninfo()), QUIET_S)
    calls = {"held": lambda: focus.held(Owner(1, 1)), "hold": lambda: focus.hold(Owner(1, 1), 1),
             "end": lambda: focus.end(Owner(1, 1))}
    with pytest.raises(VoiceFocusUnavailable):
        asyncio.run(calls[act]())


def test_unwired_no_one_has_a_focus_and_none_can_be_put() -> None:
    assert asyncio.run(NullVoiceFocus().held(Owner(1, 1))) is None
    with pytest.raises(VoiceFocusUnavailable):
        asyncio.run(NullVoiceFocus().hold(Owner(1, 1), 1))


def test_the_shipped_tunables_load_and_a_bad_file_is_refused() -> None:
    assert load().quiet_s > 0
    bads: list[object] = [{"quiet_s": 60}, {"quiet_s": 60, "closed_listed": 5, "x": 1}, {"quiet_s": 0, "closed_listed": 5},
                          {"quiet_s": "60", "closed_listed": 5}, {"quiet_s": 60, "closed_listed": 2.5},
                          {"quiet_s": True, "closed_listed": 5}, []]
    for bad in bads:
        with pytest.raises(ValueError):
            parse(bad)
