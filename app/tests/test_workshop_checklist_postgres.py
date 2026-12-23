"""Ticks over a real database and the real route: two made at once from two connections both land, the same item twice is
one change, a tick is undone after another item changed, and a closed or another person's bench takes none. A run of
ticks waits longer than other changes before she reacts."""

import asyncio
import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import pytest
from ashley.channels.wake.bench_react_config import CONFIG
from ashley.db.pool import PoolDatabase
from ashley.workshop import rules
from ashley.workshop.checklist import items_of
from ashley.workshop.commands import Add, AddItem, Edit, Tick, Undo
from ashley.workshop.model import HER, By, Owner, Text
from ashley.workshop.postgres import PostgresWorkshop
from ashley.workshop.workshop import Applied, BenchClosed, BenchNotFound, Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import household, person, run, scalar
from respond_support import ALANA, SAM, Fakes, wired as wired
from test_workshop_routes import As, command, opened, signed_in as signed_in

ITEMS = 12
BODY = json.dumps({"items": [{"id": n, "text": f"Item {n}", "done": False} for n in range(1, ITEMS + 1)]})


@asynccontextmanager
async def two_on(url: str) -> AsyncGenerator[tuple[Workshop, Workshop]]:
    """Two Workshops, each on its own connections, as two pods are."""
    first, second = PoolDatabase(url), PoolDatabase(url)
    await first.open()
    await second.open()
    try:
        yield PostgresWorkshop(first, rules.load()), PostgresWorkshop(second, rules.load())
    finally:
        await first.close()
        await second.close()


async def listed(shop: Workshop, url: str, name: str = "Willow") -> tuple[Owner, int, int]:
    """An owner, their bench and the checklist piece on it."""
    home = household(url)
    owner = Owner(home, person(url, home, name))
    bench = (await shop.open(owner, "trip")).id
    added = await shop.apply(owner, bench, Add(HER, "checklist", Text("Packing", BODY)))
    assert added.outcome == "accepted"
    return owner, bench, (await shop.read(owner, bench)).pieces[0].id


async def done(shop: Workshop, owner: Owner, bench: int) -> set[int]:
    body = (await shop.read(owner, bench)).pieces[0].text.body
    return {i.id for i in items_of(body) or () if i.done}


def outcomes(applied: list[Applied]) -> list[str]:
    return sorted(a.outcome for a in applied)


def test_ticks_of_different_items_from_two_connections_all_land(db_url: str) -> None:
    async def go() -> None:
        async with two_on(db_url) as (one, two):
            owner, bench, piece = await listed(one, db_url)
            by = By(owner.person_id)
            got = await asyncio.gather(*[(one if n % 2 else two).apply(owner, bench, Tick(by, piece, n, True))
                                         for n in range(1, ITEMS + 1)])
            assert outcomes(list(got)) == ["accepted"] * ITEMS
            assert await done(one, owner, bench) == set(range(1, ITEMS + 1))

    run(go())


def test_the_same_item_ticked_twice_at_once_is_one_change_and_one_refusal(db_url: str) -> None:
    async def go() -> None:
        async with two_on(db_url) as (one, two):
            owner, bench, piece = await listed(one, db_url)
            by = By(owner.person_id)
            for item in range(1, ITEMS + 1):
                got = await asyncio.gather(one.apply(owner, bench, Tick(by, piece, item, True)),
                                           two.apply(owner, bench, Tick(by, piece, item, True)))
                assert outcomes(list(got)) == ["accepted", "already_ticked"]

    run(go())


def test_a_tick_is_undone_after_another_item_changed(db_url: str) -> None:
    async def go() -> None:
        async with two_on(db_url) as (one, two):
            owner, bench, piece = await listed(one, db_url)
            by = By(owner.person_id)
            first = await one.apply(owner, bench, Tick(by, piece, 1, True))
            await two.apply(owner, bench, Tick(by, piece, 2, True))
            await two.apply(owner, bench, AddItem(by, piece, "Charger"))
            assert (await one.apply(owner, bench, Undo(by, first.seq))).outcome == "accepted"
            assert await done(one, owner, bench) == {2}

    run(go())


def test_a_closed_bench_and_another_persons_bench_take_no_tick(db_url: str) -> None:
    async def go() -> None:
        async with two_on(db_url) as (one, _):
            owner, bench, piece = await listed(one, db_url)
            other = Owner(owner.household_id, person(db_url, owner.household_id, "Ben"))
            with pytest.raises(BenchNotFound):
                await one.apply(other, bench, Tick(By(other.person_id), piece, 1, True))
            await one.close(owner, bench)
            with pytest.raises(BenchClosed):
                await one.apply(owner, bench, Tick(By(owner.person_id), piece, 1, True))
            assert await done(one, owner, bench) == set()

    run(go())


def test_the_route_takes_the_owners_tick_and_hides_the_bench_from_anyone_else(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    bench = opened(alana)
    status, applied = command(alana, bench.id, {"type": "add", "kind": "checklist", "title": "Packing", "body": BODY})
    assert status == 200
    tick = {"type": "tick", "piece_id": applied["piece_id"], "item_id": 1, "done": True}
    assert command(signed_in(SAM), bench.id, tick)[0] == 404
    assert command(signed_in(ALANA), bench.id, tick)[0] == 200
    again = command(alana, bench.id, tick)
    assert (again[0], again[1]["reason"]) == (409, "already_ticked")
    absent = command(alana, bench.id, {**tick, "item_id": ITEMS + 1})
    assert (absent[0], absent[1]["reason"]) == (409, "no_such_item")
    alana.post(f"/api/benches/{bench.id}/close")
    assert command(alana, bench.id, {**tick, "item_id": 2})[0] == 410


def test_a_run_of_ticks_waits_for_the_longer_pause_and_any_other_change_does_not(db_url: str) -> None:
    pause, ticks = CONFIG.pause_s, CONFIG.tick_pause_s

    def age(seconds: float) -> None:
        scalar(db_url, "WITH u AS (UPDATE bench_commands SET at = now() - make_interval(secs => %s) RETURNING 1) "
                       "SELECT count(*) FROM u", (seconds,))

    async def waiting(shop: Workshop) -> int:
        return len(await shop.unseen(pause, 10, 10, ticks))

    async def go() -> None:
        async with two_on(db_url) as (one, _):
            owner, bench, piece = await listed(one, db_url)
            by = By(owner.person_id)
            await one.apply(owner, bench, Tick(by, piece, 1, True))
            await one.apply(owner, bench, AddItem(by, piece, "Charger"))
            age(ticks - 5)
            assert await waiting(one) == 0
            age(ticks + 5)
            assert await waiting(one) == 1
            version = (await one.read(owner, bench)).pieces[0].version
            edit = await one.apply(owner, bench, Edit(by, piece, version, Text("Packing", BODY)))
            assert edit.outcome == "accepted"
            age(pause + 5)
            assert await waiting(one) == 1

    assert pause < ticks
    run(go())
