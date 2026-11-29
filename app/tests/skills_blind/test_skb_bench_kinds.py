"""A bench carries a short ordered list of kinds of work: the cap, the migration of a one-kind bench, the workshop's
list, `bench_work` adding and removing, every kind's skill loading in list order, and the route taking the list."""


import psycopg
import pytest
from alembic import command
from contract.conversations_support import run, scalar
from respond_support import Fakes
from respond_support import wired as wired
from skills_blind_support import (
    CODE,
    CONFIG,
    Rig,
    at_info,
    build,
    call,
    data,
    events,
    everything_logged,
    instructions,
    tools_env,
    tools_of,
    world,
)
from test_reminder_turns_migration import revision_named

from ashley.api.workshop_models import BenchSummary
from ashley.db.migrate import alembic_config
from ashley.skills.seeds import Seed

PLAIN = Seed("3d", "3D", "cad-design", "SEED-3D-BODY")
ELEC = Seed("electronics", "Electronics", "x", "SEED-ELEC-BODY")
SEEDS = {"code": CODE, "3d": PLAIN, "electronics": ELEC}


def bench(rig: Rig) -> int:
    return int(BenchSummary.model_validate(rig.post("/api/benches", {"title": "b"}).json()).id)


XFAIL = pytest.mark.xfail(strict=True, reason="a bench carries several kinds of work")


@XFAIL
def test_the_cap_is_a_number_in_the_skills_config() -> None:
    assert CONFIG.max_kinds_per_bench == 3  # type: ignore[attr-defined]


@XFAIL
def test_the_migration_makes_each_bench_a_list_of_its_one_kind(empty_database: str) -> None:
    this, before = revision_named("bench_kinds")
    command.upgrade(alembic_config(empty_database), before)
    url = empty_database
    home = int(scalar(url, "INSERT INTO households (name) VALUES ('Willow') RETURNING id"))
    alana = int(scalar(url, "INSERT INTO people (household_id, name) VALUES (%s, 'Alana') RETURNING id", (home,)))
    for title, work in (("a", "code"), ("b", None)):
        scalar(url, "INSERT INTO benches (household_id, owner_id, title, work) VALUES (%s, %s, %s, %s) RETURNING id",
               (home, alana, title, work))
    command.upgrade(alembic_config(url), this)
    with psycopg.connect(url) as conn:
        got = conn.execute("SELECT title, work FROM benches ORDER BY id").fetchall()
    assert got == [("a", ["code"]), ("b", [])]


@XFAIL
def test_a_bench_keeps_its_kinds_in_the_order_they_were_set(db_url: str) -> None:
    w = world(db_url)

    async def scenario() -> None:
        async with tools_env(db_url, SEEDS) as (_, workshop):
            b = (await workshop.open(w.alana, "b")).id
            await workshop.set_work(w.alana, b, ["electronics", "code", "electronics"])  # type: ignore[arg-type]
            assert (await workshop.read(w.alana, b)).bench.work == ("electronics", "code")
            await workshop.set_work(w.alana, b, [])  # type: ignore[arg-type]
            assert (await workshop.read(w.alana, b)).bench.work == ()

    run(scenario())


@XFAIL
def test_bench_work_adds_a_kind_beside_the_others_and_removes_one(db_url: str) -> None:
    w = world(db_url)

    async def scenario() -> None:
        async with tools_env(db_url, SEEDS) as (_, workshop):
            b = (await workshop.open(w.alana, "b")).id
            t = tools_of(w.alana, b)
            data(await t.call(call("bench_work", work="electronics")))
            got = data(await t.call(call("bench_work", work="code")))
            assert got["work"] == ["electronics", "code"]
            assert got["method"]["text"] == CODE.body
            data(await t.call(call("bench_work", work="code")))
            assert (await workshop.read(w.alana, b)).bench.work == ("electronics", "code")
            gone = data(await t.call(call("bench_work", work="electronics", remove=True)))
            assert gone["work"] == ["code"] and "method" not in gone
            data(await t.call(call("bench_work", work="none")))
            assert (await workshop.read(w.alana, b)).bench.work == ()

    run(scenario())


@XFAIL
def test_bench_work_refuses_a_kind_past_the_cap_and_changes_nothing(db_url: str) -> None:
    w = world(db_url)

    async def scenario() -> None:
        async with tools_env(db_url, SEEDS) as (s, workshop):
            b = (await workshop.open(w.alana, "b")).id
            t = tools_of(w.alana, b)
            for kind in ("code", "3d", "electronics"):
                data(await t.call(call("bench_work", work=kind)))
            result = await t.call(call("bench_work", work="garden", label="Garden"))
            assert result.is_error and "garden" not in {k.kind for k in await s.kinds(w.alana.household_id)}
            assert (await workshop.read(w.alana, b)).bench.work == ("code", "3d", "electronics")

    run(scenario())


@XFAIL
def test_every_kinds_skill_loads_in_list_order_and_each_is_logged_without_its_body(
        db_url: str, caplog: pytest.LogCaptureFixture) -> None:
    at_info(caplog)
    w = world(db_url)

    async def scenario() -> None:
        async with tools_env(db_url, SEEDS) as (_, workshop):
            b = (await workshop.open(w.alana, "b")).id
            await workshop.set_work(w.alana, b, ["electronics", "3d"])  # type: ignore[arg-type]
            text = await instructions(tools_of(w.alana, b))
            assert text.index("SEED-ELEC-BODY") < text.index("SEED-3D-BODY") and CODE.body not in text

    run(scenario())
    assert [(e["kind"], e["version"]) for e in events(caplog, "skills.loaded")] == [("electronics", 0), ("3d", 0)]
    assert "SEED-" not in everything_logged(caplog)


@XFAIL
def test_the_route_takes_the_list_and_refuses_one_past_the_cap(db_url: str, wired: Fakes) -> None:
    rig: Rig = build(db_url, wired)
    with rig.client:
        b = bench(rig)
        got = rig.put(f"/api/benches/{b}/work", {"work": ["code", "garden"], "label": "Garden"})
        assert got.status_code == 200 and BenchSummary.model_validate(got.json()).work == ["code", "garden"]
        assert rig.get(f"/api/benches/{b}").json()["bench"]["work"] == ["code", "garden"]
        over = rig.put(f"/api/benches/{b}/work", {"work": ["code", "garden", "a", "b"], "label": "L"})
        assert over.status_code == 422
        assert rig.put(f"/api/benches/{b}/work", {"work": ["code", "x-new", "y-new"], "label": "L"}).status_code == 422
        assert rig.put(f"/api/benches/{b}/work", {"work": []}).json()["work"] == []


