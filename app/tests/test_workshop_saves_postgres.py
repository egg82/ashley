"""Saves over a real database: written with their command and logged, read back with the newest version of each chain,
replayed from the stored log to the same saves, undone both ways, kept through a remove so its undo brings the piece back
saved, and listed across the owner's own benches only, the newest save first, a page at a time."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from ashley.db.pool import PoolDatabase
from ashley.workshop.commands import Add, Command, Link, Remove, Save, Undo, Unsave
from ashley.workshop.decide import replay
from ashley.workshop.model import HER, By, Owner, Text
from ashley.workshop.postgres import PostgresWorkshop
from ashley.workshop.rules import Kind, Rules
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import household, person, run, scalar

RULES = Rules({"note": Kind("note", "stored", "Note", 20)}, max_pieces=6, title_max_chars=12, recent_commands=5,
              undo_window=100, link_kinds={"version_of": "Version of"})


@asynccontextmanager
async def workshop_on(url: str) -> AsyncGenerator[Workshop]:
    database = PoolDatabase(url)
    await database.open()
    try:
        yield PostgresWorkshop(database, RULES)
    finally:
        await database.close()


def add(title: str) -> Add:
    return Add(HER, "note", Text(title, ""), "small")


async def applied(shop: Workshop, owner: Owner, bench: int, *commands: Command) -> list[str]:
    return [(await shop.apply(owner, bench, c)).outcome for c in commands]


def test_a_save_is_stored_logged_and_read_as_the_newest_version_of_its_chain(db_url: str) -> None:
    home = household(db_url)
    alana = Owner(home, person(db_url, home))
    me = By(alana.person_id)

    async def scenario() -> None:
        async with workshop_on(db_url) as shop:
            bench = (await shop.open(alana, "desk")).id
            got = await applied(shop, alana, bench, add("v1"), add("v2"), add("v3"), Save(me, 1),
                                Link(HER, 2, "version_of", 1), Link(HER, 3, "version_of", 2), Save(me, 1))
            assert got == ["accepted"] * 6 + ["already_saved"]
            assert scalar(db_url, "SELECT seq FROM bench_saves WHERE bench_id = %s AND piece_id = 1", (bench,)) == 4
            view = await shop.read(alana, bench)
            assert [(s.piece_id, s.newest_id) for s in view.saved] == [(1, 3)]
            assert [p.changed_by for p in view.pieces] == [1, 2, 3]
            assert isinstance(view.recent[-1].command, Save) and view.recent[-1].outcome == "already_saved"
            log = await shop.log(alana, bench)
            state = replay([r.command for r in log], RULES, "desk")[-1].state
            assert state.saved == {s.piece_id for s in view.saved}

    run(scenario())


def test_undo_both_ways_and_a_removed_piece_comes_back_saved(db_url: str) -> None:
    home = household(db_url)
    alana = Owner(home, person(db_url, home))
    me = By(alana.person_id)

    async def scenario() -> None:
        async with workshop_on(db_url) as shop:
            bench = (await shop.open(alana, "desk")).id
            await applied(shop, alana, bench, add("a"), add("b"), Save(me, 1))
            assert await applied(shop, alana, bench, Undo(me, 3)) == ["accepted"]
            assert (await shop.read(alana, bench)).saved == ()
            assert await applied(shop, alana, bench, Save(me, 2), Unsave(me, 2), Undo(me, 6)) == ["accepted"] * 3
            assert [s.piece_id for s in (await shop.read(alana, bench)).saved] == [2]
            assert await applied(shop, alana, bench, Remove(me, 2)) == ["accepted"]
            assert (await shop.read(alana, bench)).saved == ()
            assert scalar(db_url, "SELECT count(*) FROM bench_saves WHERE bench_id = %s", (bench,)) == 1
            assert await applied(shop, alana, bench, Undo(me, 8)) == ["accepted"]
            assert [s.piece_id for s in (await shop.read(alana, bench)).saved] == [2]
            state = replay([r.command for r in await shop.log(alana, bench)], RULES, "desk")[-1].state
            assert state.saved == {2}

    run(scenario())


def test_the_person_wide_list_is_the_owners_own_newest_save_first_a_page_at_a_time(db_url: str) -> None:
    home = household(db_url)
    alana = Owner(home, person(db_url, home, "alana"))
    sam = Owner(home, person(db_url, home, "sam"))

    async def scenario() -> None:
        async with workshop_on(db_url) as shop:
            first = (await shop.open(alana, "one")).id
            second = (await shop.open(alana, "two")).id
            theirs = (await shop.open(sam, "sam's")).id
            await applied(shop, alana, first, add("a"), add("b"), Save(By(alana.person_id), 1))
            await applied(shop, sam, theirs, add("x"), Save(By(sam.person_id), 1))
            await applied(shop, alana, second, add("c"), Save(By(alana.person_id), 1))
            await applied(shop, alana, first, Save(By(alana.person_id), 2))
            await shop.close(alana, first)
            every = await shop.saved(alana, None, None, 10)
            assert [(s.bench_id, s.piece_id) for s in every] == [(first, 2), (second, 1), (first, 1)]
            page = await shop.saved(alana, None, None, 2)
            assert [(s.bench_id, s.piece_id) for s in page] == [(first, 2), (second, 1)]
            rest = await shop.saved(alana, None, page[-1].id, 2)
            assert [(s.bench_id, s.piece_id) for s in rest] == [(first, 1)]
            assert [(s.bench_id, s.piece_id) for s in await shop.saved(alana, second, None, 10)] == [(second, 1)]
            assert await shop.saved(alana, theirs, None, 10) == ()
            assert [s.bench_id for s in await shop.saved(sam, None, None, 10)] == [theirs]

    run(scenario())
