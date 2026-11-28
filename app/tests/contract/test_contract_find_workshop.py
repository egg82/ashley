"""Blind contract for `GET /api/benches/search`, written from the route's interface and the Workshop decision ("Per
person by default") alone, over a real Postgres Workshop: a person finds their own benches and pieces by what they say
now, and never another person's."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx
from fastapi import FastAPI
from ashley import services
from ashley.api.bench_search_models import BenchMatches
from ashley.api.person import person_signed_in
from ashley.db.pool import PoolDatabase
from ashley.live.live import Live
from ashley.main import create_app
from ashley.people.model import Person
from ashley.settings import Settings
from ashley.signin.model import SignedIn
from ashley.workshop import rules as workshop_rules
from ashley.workshop.commands import Add, Archive, Edit, Rename
from ashley.workshop.model import By, Owner, Text
from ashley.workshop.postgres import PostgresWorkshop
from ashley.workshop.workshop import Workshop
from contract.conversations_support import household, person, run
from live_support import FakeLive

PUBLIC = "https://ashley.test"
WORD = "zeppelin"


@dataclass
class World:
    workshop: Workshop
    alana: Owner
    sam: Owner
    apps: dict[str, FastAPI]

    def client(self, who: str) -> httpx.AsyncClient:
        """A client signed in as `who`: the route reads the person from the session, as the real app does."""
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=self.apps[who]), base_url=PUBLIC)

    async def bench(self, owner: Owner, title: str) -> int:
        return (await self.workshop.open(owner, title)).id

    async def add(self, owner: Owner, bench: int, title: str, body: str, kind: str = "document") -> int:
        applied = await self.workshop.apply(owner, bench, Add(By(owner.person_id), kind, Text(title, body), "small"))
        assert applied.outcome == "accepted" and applied.piece_id is not None
        return applied.piece_id


def _app(who: Person) -> FastAPI:
    app = create_app(Settings(database_url="", build_version="t", public_url=PUBLIC))
    app.dependency_overrides[person_signed_in] = lambda: SignedIn(1, who)
    return app


async def found(w: World, who: str, query: str = WORD, **params: str | int) -> BenchMatches:
    async with w.client(who) as client:
        got = await client.get("/api/benches/search", params={"q": query, **params})
    assert got.status_code == 200, got.text
    return BenchMatches.model_validate(got.json())


def keys(got: BenchMatches) -> set[tuple[int, int | None]]:
    return {(m.bench_id, m.piece_id) for m in got.benches_found}


@asynccontextmanager
async def world(url: str) -> AsyncGenerator[World]:
    home = household(url)
    alana = Person(person(url, home, "Alana"), home, "Alana")
    sam = Person(person(url, home, "Sam"), home, "Sam")
    apps = {"alana": _app(alana), "sam": _app(sam)}
    db = PoolDatabase(url)
    await db.open()
    services.register(Live, FakeLive())
    try:
        workshop = PostgresWorkshop(db, workshop_rules.load())
        services.register(Workshop, workshop)
        yield World(workshop, Owner(home, alana.id), Owner(home, sam.id), apps)
    finally:
        await db.close()


def test_a_person_finds_only_their_own_benches_and_pieces(db_url: str) -> None:
    async def scenario() -> None:
        async with world(db_url) as w:
            kitchen = await w.bench(w.alana, f"the {WORD} build")
            doc = await w.add(w.alana, kitchen, "plan", f"gas bags for the {WORD}")
            note = await w.add(w.alana, kitchen, f"{WORD} note", "nothing else", "note")
            await w.add(w.alana, kitchen, "unrelated", "nothing here")
            site = await w.add(w.alana, kitchen, "a page", f"https://example.test/{WORD}", "site")
            shelved = await w.add(w.alana, kitchen, "old", f"an old {WORD} idea")
            await w.workshop.apply(w.alana, kitchen, Archive(By(w.alana.person_id), shelved))
            closed = await w.bench(w.alana, f"{WORD} archive")
            await w.workshop.close(w.alana, closed)
            theirs = await w.bench(w.sam, f"sam's secret {WORD}")
            theirs_piece = await w.add(w.sam, theirs, "private", f"sam alone has a {WORD}")

            got = await found(w, "alana")

            assert keys(got) == {(kitchen, None), (kitchen, doc), (kitchen, note), (kitchen, shelved), (closed, None)}
            assert (kitchen, site) not in keys(got)
            assert all(b != theirs for b, _ in keys(got)) and (theirs, theirs_piece) not in keys(got)
            assert all(WORD in m.snippet for m in got.benches_found)

            control = await found(w, "sam")
            assert keys(control) == {(theirs, None), (theirs, theirs_piece)}

    run(scenario())


def test_a_piece_is_found_by_what_it_says_now(db_url: str) -> None:
    async def scenario() -> None:
        async with world(db_url) as w:
            bench = await w.bench(w.alana, "plans")
            piece = await w.add(w.alana, bench, "draft", f"a {WORD} in the hangar")
            assert keys(await found(w, "alana")) == {(bench, piece)}
            await w.workshop.apply(w.alana, bench, Edit(By(w.alana.person_id), piece, 1, Text("draft", "a blimp instead")))
            assert (await found(w, "alana")).benches_found == []
            assert keys(await found(w, "alana", "blimp")) == {(bench, piece)}
            await w.workshop.apply(w.alana, bench, Rename(By(w.alana.person_id), f"{WORD} plans"))
            assert keys(await found(w, "alana")) == {(bench, None)}

    run(scenario())


def test_the_best_match_comes_first_and_limit_caps_the_list(db_url: str) -> None:
    async def scenario() -> None:
        async with world(db_url) as w:
            bench = await w.bench(w.alana, "plans")
            await w.add(w.alana, bench, "far", f"{WORD} and a long tail of words about nothing in particular at all")
            near = await w.add(w.alana, bench, f"{WORD} {WORD}", f"{WORD} {WORD} {WORD}")
            await w.add(w.alana, bench, "none", "nothing here")
            both = await found(w, "alana")
            assert len(both.benches_found) == 2 and both.benches_found[0].piece_id == near
            assert [m.piece_id for m in (await found(w, "alana", limit=1)).benches_found] == [near]

    run(scenario())


def test_a_query_that_matches_nothing_is_an_empty_list_and_a_bad_request_is_refused(db_url: str) -> None:
    async def scenario() -> None:
        async with world(db_url) as w:
            assert (await found(w, "alana", "nothingmatchesthis")).benches_found == []
            assert (await found(w, "alana", "the")).benches_found == []
            async with w.client("alana") as client:
                assert (await client.get("/api/benches/search", params={"q": WORD, "limit": 0})).status_code == 422
                assert (await client.get("/api/benches/search")).status_code == 422

    run(scenario())
