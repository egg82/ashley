"""The erasure as the app starts it: `wiring.leased` run by `wiring_singletons.singletons` under a real `PostgresLease`, over
a migrated database. Who it erases among people in every state a removal can be in, that it does nothing without the lease,
and that a tick that raises is not its last."""

import asyncio
import contextlib
import logging
from collections.abc import AsyncGenerator, Callable, Coroutine, Sequence
from contextlib import asynccontextmanager
from functools import partial
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest
from ashley import main, services, wiring, wiring_singletons
from ashley.db.database import Database
from ashley.people import erase_job
from ashley.people.erase import Due, Erasure
from ashley.people.removal import Removed
from ashley.referee.lease import Body, Lease
from ashley.referee.postgres_lease import PostgresLease
from ashley.settings import Settings
from ashley.signin import policy
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, scalar
from fastapi.testclient import TestClient
from people_erase_home_support import Home, erased, removed, unmarked
from people_erase_home_support import home as home
from people_erase_rows_support import Seeds, after, dump
from people_erase_support import opened, seed
from removal_support import KEEP_DAYS, once

INTERVAL_S = 0.05


class OnlyTheErasure(PostgresLease):
    """The real lease for `people_erase`; every other singleton is not started."""

    async def run(self, name: str, body: Body) -> None:
        if name == erase_job.NAME:
            await super().run(name, body)


@asynccontextmanager
async def started(url: str) -> AsyncGenerator[None]:
    """The app's singletons on one pod, stopped on leaving."""
    lease = OnlyTheErasure(url, INTERVAL_S)
    async with opened(url) as database:
        services.register(Database, database)
        services.register(Lease, lease)
        running = asyncio.gather(*wiring_singletons.singletons(
            Settings(database_url=url, build_version="t"), wiring.leased()))
        try:
            yield
        finally:
            running.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await running
            services.unregister(Lease)
            services.unregister(Database)


def logged(caplog: pytest.LogCaptureFixture, event: str) -> int:
    return sum(record.msg == event for record in caplog.records)


async def until(done: Callable[[], bool]) -> None:
    while not done():
        await asyncio.sleep(0.01)


def go(scenario: Coroutine[Any, Any, None]) -> None:
    async def limited() -> None:
        await asyncio.wait_for(scenario, 25)
    asyncio.run(limited())


def one_tick(url: str, caplog: pytest.LogCaptureFixture) -> None:
    caplog.clear()

    async def scenario() -> None:
        async with started(url):
            await until(lambda: logged(caplog, "people.erase_tick_finished") == 1)
    go(scenario())


@pytest.fixture(autouse=True)
def every_line(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, "ashley")


@pytest.fixture
def four(home: Home) -> Home:
    """Ben is past the period, Ana a day short of it, Cy was removed and put back, and Kim was never removed. Each has
    rows of their own, and nobody else is due."""
    people = home.people
    with psycopg.connect(home.url) as conn:
        seed(Seeds(conn), people.first, people.ana, people.cy, one_each=False)
    scalar(home.url, "UPDATE people SET erased_at = now() WHERE name = 'Past' RETURNING id")
    assert isinstance(once(home.url, lambda r: r.remove(people.first, people.cy, people.ana)), Removed)
    assert once(home.url, lambda r: r.restore(people.first, people.cy, people.ana)) == "restored"
    removed(home.url, people.ana, f"{KEEP_DAYS - 1} days")
    return Home(people, dump(home.url), home.marks, home.kims, home.cys)


def test_only_the_one_past_the_period_is_erased_and_a_second_run_changes_nothing(
        four: Home, caplog: pytest.LogCaptureFixture) -> None:
    assert policy.load().removed_keep_days == KEEP_DAYS
    one_tick(four.url, caplog)
    assert erased(four.url, four.ben)
    once_run = dump(four.url)
    one_tick(four.url, caplog)
    assert dump(four.url) == once_run
    assert unmarked(four.url, four.ben) == after(four.before, four.marks)


def test_the_app_starts_it_among_its_singletons_with_the_numbers_of_the_sign_in_policy(
        db_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    given: dict[str, Body] = {}

    def singletons(settings: Settings, more: Sequence[tuple[str, Body]] = ()) -> list[Coroutine[Any, Any, None]]:
        given.update(more)
        return []
    monkeypatch.setattr(main, "wiring_singletons", SimpleNamespace(singletons=singletons))
    with TestClient(main.create_app(Settings(database_url=db_url, build_version="t"))) as client:
        assert client.get("/api/ready").status_code == 200
    body, kept = given[erase_job.NAME], policy.load()
    assert isinstance(body, partial) and body.func is erase_job.run
    assert body.args == (kept.removed_keep_days, kept.erase_tick_s, kept.erase_warn_after_s)


async def idle() -> None:
    await asyncio.Event().wait()


def test_while_another_pod_holds_the_lease_nobody_is_erased(home: Home, caplog: pytest.LogCaptureFixture) -> None:
    async def scenario() -> None:
        other = asyncio.create_task(PostgresLease(home.url, INTERVAL_S).run(erase_job.NAME, idle))
        await until(lambda: logged(caplog, "lease.taken") == 1)
        async with started(home.url):
            await until(lambda: logged(caplog, "lease.held_elsewhere") == 1)
            await asyncio.sleep(INTERVAL_S * 4)
            assert logged(caplog, "people.erase_tick_started") == 0
            other.cancel()
            await until(lambda: logged(caplog, "people.erase_tick_finished") == 1)
    go(scenario())
    assert erased(home.url, home.ben)


def test_a_tick_that_raises_is_run_again(
        home: Home, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    due, asked = Erasure.due, 0

    async def breaks_once(self: Erasure) -> tuple[Due, ...]:
        nonlocal asked
        asked += 1
        if asked == 1:
            raise RuntimeError("planted")
        return await due(self)
    monkeypatch.setattr(Erasure, "due", breaks_once)
    one_tick(home.url, caplog)
    assert logged(caplog, "people.erase_tick_started") == 2 and logged(caplog, "lease.taken") == 2
    assert erased(home.url, home.ben)
