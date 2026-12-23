"""The files sweep over her looks' prefix, on the real `bench_looks` and `bench_job_looks`: a picture goes only once no
row of either names it for its own household, a failure to read one prefix's names spares that prefix alone, and a
picture stored again while the pass is at work is not deleted."""

import asyncio
import hashlib
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest
from files_support import sync
from ashley import services
from ashley.db.database import Database
from ashley.db.pool import PoolDatabase
from ashley.files import config as files_config, sweep
from ashley.files.memory import MemoryStore
from ashley.files.mirror import MirroredStore
from ashley.files.orphans import PostgresCandidates
from ashley.files.store import ObjectStore
from ashley.looks.file_references import named_keys
from ashley.looks.keys import PREFIX, key_of
from ashley.looks.looks import JobLook, Looks, NewLook
from ashley.inference.model import Image
from ashley.looks.postgres import PostgresLooks
from ashley.tools import bench_picture
from contract.conversations_support import db_url as db_url, household, migrated_template as migrated_template, person, scalar

CONFIG = files_config.load()
NOW = datetime(2030, 1, 1, 12, 0, tzinfo=UTC)
OLD = timedelta(seconds=CONFIG.sweep_grace_s + 1)
SHA, OTHER = "a" * 64, "b" * 64
BENCH = "bench/1/" + "c" * 64


@dataclass(frozen=True)
class Home:
    id: int
    conversation: int
    turn: int
    job: int


def home(url: str, name: str) -> Home:
    house = household(url, name)
    who = person(url, house, "Alana")
    conversation = int(scalar(url, "INSERT INTO conversations (household_id, kind) VALUES (%s, 'chat') RETURNING id",
                              (house,)))
    turn = int(scalar(url, "INSERT INTO turns (conversation_id, household_id, author, text) "
                           "VALUES (%s, %s, 'person', 'look') RETURNING id", (conversation, house)))
    bench = int(scalar(url, "INSERT INTO benches (household_id, owner_id, title) VALUES (%s, %s, 'b') RETURNING id",
                       (house, who)))
    job = int(scalar(url, "INSERT INTO bench_jobs (household_id, person_id, bench_id, conversation_id, turn_id, group_id, "
                          "worker, title, brief, piece_id) VALUES (%s, %s, %s, %s, %s, 1, 'agent', 't', 'b', 1) "
                          "RETURNING id", (house, who, bench, conversation, turn)))
    return Home(house, conversation, turn, job)


@dataclass
class World:
    url: str
    looks: PostgresLooks
    sites: list[MemoryStore]
    candidates: PostgresCandidates

    async def turn_look(self, of: Home, sha: str = SHA) -> None:
        await self.looks.keep(NewLook(of.id, of.conversation, of.turn, "c1", None, None, sha, "image/jpeg", 1))

    async def job_look(self, of: Home, sha: str = SHA) -> None:
        await self.looks.keep_for_job(JobLook(of.id, of.job, "c1", 1, sha, "image/jpeg", 1))

    def hold(self, key: str, age: timedelta = OLD) -> None:
        for site in self.sites:
            site.objects[key] = b"x"
            site.written[key] = NOW - age

    def holds(self, key: str) -> list[bool]:
        return [key in site.objects for site in self.sites]

    async def pass_(self, **readers: sweep.Referenced) -> sweep.Swept | None:
        referenced = {PREFIX: readers.get("look", named_keys), "bench/": readers.get("bench", nothing)}
        return await sweep.run_once(MirroredStore(list(self.sites)), referenced, self.candidates, CONFIG, lambda: NOW)

    async def passes(self) -> None:
        for _ in range(3):
            await self.pass_()


async def nothing() -> frozenset[str]:
    return frozenset()


async def broken() -> frozenset[str]:
    raise RuntimeError("database gone")


@asynccontextmanager
async def world(url: str) -> AsyncGenerator[World]:
    db = PoolDatabase(url)
    await db.open()
    sites = [MemoryStore(lambda: NOW), MemoryStore(lambda: NOW)]
    services.register(Database, db)
    services.register(ObjectStore, MirroredStore(list(sites)))
    try:
        yield World(url, PostgresLooks(db), sites, PostgresCandidates())
    finally:
        services.unregister(Database)
        services.unregister(ObjectStore)
        await db.close()


@sync
async def test_a_look_either_table_names_stays_and_one_nothing_names_goes_from_every_site(db_url: str) -> None:
    alana = home(db_url, "one")
    by_turn, by_job, gone = (key_of(alana.id, s * 64) for s in "abd")
    async with world(db_url) as w:
        await w.turn_look(alana, "a" * 64)
        await w.job_look(alana, "b" * 64)
        for key in (by_turn, by_job, gone):
            w.hold(key)
        await w.pass_()
        assert w.holds(gone) == [True, True] and await w.candidates.load() == {gone}
        await w.pass_()
        assert w.holds(gone) == [False, False]
        assert w.holds(by_turn) == [True, True] and w.holds(by_job) == [True, True]


@sync
async def test_the_same_picture_is_kept_for_the_household_that_names_it_alone(db_url: str) -> None:
    alana, zed = home(db_url, "one"), home(db_url, "two")
    async with world(db_url) as w:
        await w.turn_look(alana)
        w.hold(key_of(alana.id, SHA))
        w.hold(key_of(zed.id, SHA))
        await w.passes()
        assert w.holds(key_of(alana.id, SHA)) == [True, True] and w.holds(key_of(zed.id, SHA)) == [False, False]


@sync
async def test_a_picture_stays_while_any_row_names_it(db_url: str) -> None:
    alana = home(db_url, "one")
    key = key_of(alana.id, SHA)
    async with world(db_url) as w:
        await w.turn_look(alana)
        await w.job_look(alana)
        w.hold(key)
        scalar(db_url, "DELETE FROM bench_looks RETURNING id")
        await w.passes()
        assert w.holds(key) == [True, True]
        scalar(db_url, "DELETE FROM bench_job_looks RETURNING id")
        await w.passes()
        assert w.holds(key) == [False, False]


@sync
async def test_a_picture_younger_than_the_grace_stays(db_url: str) -> None:
    async with world(db_url) as w:
        key = key_of(1, SHA)
        w.hold(key, timedelta(seconds=CONFIG.sweep_grace_s - 1))
        await w.passes()
        assert w.holds(key) == [True, True] and await w.candidates.load() == frozenset()


@sync
async def test_a_site_that_is_down_does_not_stop_the_other(db_url: str) -> None:
    async with world(db_url) as w:
        key = key_of(1, SHA)
        w.hold(key)
        w.sites[0].down = True
        await w.passes()
        assert w.holds(key) == [True, False]


@pytest.mark.parametrize("failing", ["look", "bench"])
@sync
async def test_names_that_cannot_be_read_spare_their_prefix_and_not_the_other(db_url: str, failing: str) -> None:
    look = key_of(1, SHA)
    spared, swept = (look, BENCH) if failing == "look" else (BENCH, look)
    async with world(db_url) as w:
        w.hold(look)
        w.hold(BENCH)
        await w.pass_()
        for _ in range(2):
            await w.pass_(**{failing: broken})
        assert w.holds(spared) == [True, True] and w.holds(swept) == [False, False]
        assert await w.candidates.load() == {spared}
        await w.pass_()
        assert w.holds(spared) == [False, False]


@sync
async def test_a_picture_stored_again_after_the_names_were_read_is_not_deleted(db_url: str) -> None:
    alana = home(db_url, "one")
    key = key_of(alana.id, SHA)
    async with world(db_url) as w:
        w.hold(key)
        await w.pass_()

        async def looked_again_meanwhile() -> frozenset[str]:
            names = await named_keys()
            await w.looks.storing(alana.id, SHA)
            await services.get(ObjectStore).put(key, b"x")
            await w.turn_look(alana)
            return names

        await w.pass_(look=looked_again_meanwhile)
        assert w.holds(key) == [True, True]


@sync
async def test_a_picture_she_is_given_is_taken_out_of_the_candidates(db_url: str) -> None:
    alana = home(db_url, "one")
    picture = Image("image/jpeg", b"seen")
    key = key_of(alana.id, hashlib.sha256(picture.data).hexdigest())
    async with world(db_url) as w:
        services.register(Looks, w.looks)
        try:
            for keep in (bench_picture.keep(alana.id, (alana.conversation, alana.turn), "c1", None, None, picture),
                         bench_picture.keep_for_job(alana.id, alana.job, "c1", 1, picture)):
                await w.candidates.save(frozenset({key}))
                await keep
                assert await w.candidates.load() == frozenset()
        finally:
            services.unregister(Looks)


@sync
async def test_storing_a_picture_waits_out_a_delete_of_it_under_way(db_url: str) -> None:
    key = key_of(1, SHA)
    async with world(db_url) as w:
        await w.candidates.save(frozenset({key}))
        async with w.candidates.holding(key) as still:
            assert still
            storing = asyncio.create_task(w.looks.storing(1, SHA))
            done, _ = await asyncio.wait({storing}, timeout=0.5)
            assert not done
        await storing


@sync
async def test_each_prefix_is_counted_in_the_log_and_no_key_is(db_url: str, caplog: pytest.LogCaptureFixture) -> None:
    async with world(db_url) as w:
        w.hold(key_of(1, SHA))
        w.hold(key_of(1, OTHER))
        w.hold(BENCH)
        with caplog.at_level(logging.INFO):
            await w.pass_()
            await w.pass_()
    swept = [dict(getattr(r, "fields", {})) for r in caplog.records if r.getMessage() == "files.swept"]
    assert [(s["prefix"], s["seen"], s["unreferenced"], s["deleted"]) for s in swept[-2:]] == [
        ("look", 2, 2, 4), ("bench", 1, 1, 2)]
    text = "\n".join(f"{r.getMessage()} {getattr(r, 'fields', {})!r}" for r in caplog.records)
    assert SHA not in text and OTHER not in text and "c" * 64 not in text
