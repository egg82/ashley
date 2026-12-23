"""Her `bench_simulate`: a model piece run for a simulation profile beside its design run. The run is given `sim.json`,
the roles of the latest design run decide whether the profile fits, each study comes back with its numbers or why it was
skipped, and `sim.json` is never among the files a bench's run leaves."""

import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest

from ashley import services
from ashley.api.bench_sim_models import PieceStudies
from ashley.api.benches import detail_of
from ashley.db.pool import PoolDatabase
from ashley.errands.jobs_config import CONFIG as JOBS
from ashley.files.memory import MemoryStore
from ashley.files.store import ObjectStore
from ashley.inference.model import ToolCall
from ashley.runs.model import DESIGN, Output
from ashley.runs.runs import Runs
from ashley.tools.bench_run import BenchRunTools
from ashley.workshop import sims
from ashley.workshop.commands import Edit, Run
from ashley.workshop.installs import Installs
from ashley.workshop.installs_postgres import PostgresInstalls
from ashley.workshop.model import By, Owner, Text
from ashley.workshop.run_piece import run_piece
from ashley.workshop.shadow import load as load_shadow
from ashley.workshop.shadows import Shadows
from ashley.workshop.shadows_postgres import PostgresShadows
from ashley.workshop.workshop import Workshop
from bench_run_support import OK, Box, code, world
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import household, person, run, scalar

SOLVED: dict[str, Any] = {
    "part": "arm", "material": "PLA", "skip_reason": None,
    "mesh": {"nodes": 900, "elements": 400, "size_mm": 2.0, "mean_thickness_mm": 3.0, "elements_through_thickness": 1.5},
    "seconds": 1.2, "peak_von_mises_mpa": 4.0,
    "peak": {"point_mm": [0, 1, 2], "nearest_named_face": "root", "distance_to_it_mm": 0},
    "max_deflection_mm": 0.1, "deflection_at_mm": [40, 0, 0], "safety_factor": {"low": 8.0, "high": 9.0},
    "min_safety_factor": 2.0,
    "basis": {"strength_across_layers_mpa": [32, 36], "layer_axis": "Z", "material_source": "a sheet", "assumed": [],
              "note": "n"},
    "view": "stress_arm.glb"}
SKIPPED = {"part": "peg", "material": "PLA", "skip_reason": "too_large", "detail": "too many nodes"}
UNASKED = {"part": "arm", "material": "PLA", "skip_reason": "not_asked", "detail": "d"}
FIT: dict[str, Any] = {"name": "fit", "actual": 1.0, "op": ">=", "target": 2.0, "tolerance": 0.0, "rests_on": []}


def reported(*roles: str, studies: list[dict[str, Any]] | None = None) -> Output:
    """A finished model run of one part per role, which also left a `sim.json`."""
    parts = [{"name": f"p{i}", "role": role, "volume": 9.0, "bbox": {"min": [0, 0, 0], "max": [4, 3, 1]}}
             for i, role in enumerate(roles)]
    report: dict[str, Any] = {"unit": "mm", "parts": parts, "triangles": 12, "checks": [FIT]}
    if studies is not None:
        report["fea"] = {"studies": studies}
    return replace(OK, files={"out/report.json": json.dumps(report), "sim.json": "{}", "note.txt": "n"},
                   skipped=("sim.json", "big.bin"))


@dataclass
class Bench:
    url: str
    owner: Owner
    id: int
    box: Box

    def tools(self, turn: tuple[int, int] | None = None) -> BenchRunTools:
        return BenchRunTools(self.owner.household_id, self.owner.person_id or 0, self.id, *(turn or (None, None)))

    async def designed(self, language: str = "build123d") -> None:
        assert (await run_piece(self.owner, self.id, Run(By(None), 1, 1, language))).finished is not None

    async def simulate(self, *, turn: tuple[int, int] | None = None, **args: object) -> tuple[bool, str]:
        given = {"piece_id": 1, "base_version": 1, "profile": "fea", **args}
        got = await self.tools(turn).call(ToolCall("s", "bench_simulate", given))
        return got.is_error, got.content


@asynccontextmanager
async def bench(url: str, *outputs: Output) -> AsyncGenerator[Bench]:
    home = household(url)
    owner = Owner(home, person(url, home))
    box = Box(outputs=list(outputs), offered=("python", "build123d"))
    async with world(url, box):
        services.register(ObjectStore, MemoryStore())
        try:
            shop = services.get(Workshop)
            made = (await shop.open(owner, "b")).id
            await shop.apply(owner, made, code(owner))
            yield Bench(url, owner, made, box)
        finally:
            services.unregister(ObjectStore)


def test_a_simulation_is_given_sim_json_and_answers_with_each_study_and_the_checks(db_url: str) -> None:
    async def scenario() -> None:
        async with bench(db_url, reported("structural"), reported("structural", studies=[SOLVED, SKIPPED])) as b:
            await b.designed()
            error, content = await b.simulate()
            assert not error, content
            got = json.loads(content)
            assert (got["version"], got["profile"], got["outcome"]) == (1, "fea", "ran")
            solved, skipped = got["studies"]
            assert solved["peak_von_mises_mpa"] == 4.0 and solved["skip_reason"] is None and "detail" not in solved
            assert skipped == SKIPPED
            assert [(c["name"], c["verdict"]) for c in got["checks"]] == [("fit", "fail")]
            assert "sim.json" not in b.box.jobs[0].files
            assert json.loads(b.box.jobs[1].files["sim.json"]) == {"profile": "fea", "max_nodes": 6000, "budget_s": 40}
            assert str(scalar(db_url, "SELECT purpose FROM code_runs ORDER BY id DESC LIMIT 1", ())) == "fea"

    run(scenario())


def test_sim_json_is_never_among_the_files_a_run_leaves(db_url: str) -> None:
    async def scenario() -> None:
        async with bench(db_url, reported("structural")) as b:
            await b.designed()
            await b.simulate()
            await b.designed()
            runs = services.get(Runs)
            last = (await runs.last_on_bench(b.owner.household_id, b.id))[1]
            (sim,) = (await runs.sims_on_bench(b.owner.household_id, b.id))[1]
            for kept in (last, sim):
                assert kept.output is not None
                assert set(kept.output.files) == {"out/report.json", "note.txt"} and kept.output.skipped == ("big.bin",)
            assert last.purpose == DESIGN and "sim.json" not in b.box.jobs[2].files

    run(scenario())


def test_a_design_run_never_starts_with_a_sim_json_an_older_run_left(db_url: str) -> None:
    async def scenario() -> None:
        async with bench(db_url, reported("structural")) as b:
            await b.designed()
            scalar(db_url, "UPDATE code_runs SET out_files = out_files || '{\"sim.json\": \"{}\"}' RETURNING id", ())
            await b.designed()
            assert "sim.json" not in b.box.jobs[1].files and b.box.jobs[1].files["note.txt"] == "n"

    run(scenario())


@pytest.mark.parametrize("roles, args, runs", [
    (("decorative", "reference"), {}, False),
    (("decorative",), {"despite_mismatch": True}, True),
    (("decorative", "moving"), {}, True),
    (("decorative", "unknown"), {}, True),
    ((), {}, True),
])
def test_refused_as_a_mismatch_only_when_every_role_is_known_and_none_suits(
        db_url: str, roles: tuple[str, ...], args: dict[str, Any], runs: bool) -> None:
    async def scenario() -> None:
        async with bench(db_url, reported(*roles)) as b:
            await b.designed()
            error, content = await b.simulate(**args)
            assert (not error, len(b.box.jobs)) == (runs, 2 if runs else 1), content
            assert runs or content.startswith("mismatch:")

    run(scenario())


def test_without_a_design_run_of_this_version_it_says_what_is_missing(db_url: str) -> None:
    async def scenario() -> None:
        async with bench(db_url, reported("structural")) as b:
            error, content = await b.simulate()
            assert error and content.startswith("no_design_run:") and "no design run" in content and not b.box.jobs
            await b.designed()
            await services.get(Workshop).apply(b.owner, b.id, Edit(By(b.owner.person_id), 1, 1, Text("c", "show()")))
            error, content = await b.simulate(base_version=2)
            assert error and "of version 1" in content and len(b.box.jobs) == 1

    run(scenario())


@pytest.mark.parametrize("ended, said", [
    (replace(OK, exit_code=1), "exit code 1"), (replace(OK, outcome="timed_out", exit_code=None), "timed_out")])
def test_a_design_run_that_left_no_report_is_named_and_nothing_runs(db_url: str, ended: Output, said: str) -> None:
    async def scenario() -> None:
        async with bench(db_url, ended) as b:
            await b.designed()
            for anyway in (False, True):
                error, content = await b.simulate(despite_mismatch=anyway)
                assert error and content.startswith("no_design_run:") and said in content
            assert len(b.box.jobs) == 1

    run(scenario())


def test_a_piece_that_last_ran_in_another_language_is_not_simulated(db_url: str) -> None:
    async def scenario() -> None:
        async with bench(db_url, reported("structural")) as b:
            await b.designed("python")
            error, content = await b.simulate()
            assert error and content.startswith("not_a_model:") and len(b.box.jobs) == 1

    run(scenario())


@pytest.mark.parametrize("args", [{"profile": "cfd"}, {"profile": 1}, {"despite_mismatch": "yes"}, {"base_version": "1"}])
def test_bad_arguments_run_nothing(db_url: str, args: dict[str, Any]) -> None:
    async def scenario() -> None:
        async with bench(db_url, reported("structural")) as b:
            await b.designed()
            error, content = await b.simulate(**args)
            assert error and content.startswith("bad_arguments:") and len(b.box.jobs) == 1

    run(scenario())


def test_it_counts_and_is_refused_under_the_turns_run_cap(db_url: str) -> None:
    async def scenario() -> None:
        async with bench(db_url, reported("structural")) as b:
            talk = int(scalar(db_url, "INSERT INTO conversations (household_id, kind) VALUES (%s, 'brainstorm') "
                                      "RETURNING id", (b.owner.household_id,)))
            turn = int(scalar(db_url, "INSERT INTO turns (conversation_id, household_id, author, text) "
                                      "VALUES (%s, %s, 'person', 't') RETURNING id", (talk, b.owner.household_id)))
            await b.designed()
            for _ in range(JOBS.max_runs_per_turn):
                assert not (await b.simulate(turn=(talk, turn)))[0]
            error, content = await b.simulate(turn=(talk, turn))
            assert error and content.startswith("hand_off:") and len(b.box.jobs) == 1 + JOBS.max_runs_per_turn

    run(scenario())


def test_it_is_offered_as_a_change_at_the_runs_tier_only_where_the_profiles_language_runs(db_url: str) -> None:
    async def scenario() -> None:
        async with bench(db_url, OK) as b:
            specs = {s.name: s for s in (await b.tools().catalogue()).specs}
            assert (specs["bench_simulate"].reads, specs["bench_simulate"].tier) == (False, specs["bench_run"].tier)
            b.box.offered = ("python",)
            assert "bench_simulate" not in {s.name for s in (await b.tools().catalogue()).specs}

    run(scenario())


@pytest.mark.parametrize("studies, said", [([UNASKED, SKIPPED], True), ([SOLVED, SKIPPED], False), (None, False)])
def test_a_design_runs_readout_says_a_study_was_declared_and_not_asked_for(
        db_url: str, studies: list[dict[str, Any]] | None, said: bool) -> None:
    async def scenario() -> None:
        async with bench(db_url, reported("structural", studies=studies)) as b:
            ran = await b.tools().call(ToolCall("r", "bench_run", {"piece_id": 1, "base_version": 1,
                                                                   "language": "build123d"}))
            last = await b.tools().call(ToolCall("l", "bench_last_run", {"piece_id": 1}))
            for got in (json.loads(ran.content), json.loads(last.content)):
                assert ("simulation" in got) is said
                assert not said or ("arm" in got["simulation"] and "peg" not in got["simulation"])

    run(scenario())


@pytest.mark.parametrize("studies, note, read", [
    (None, "declared no study", []),
    ([{**SKIPPED, "peak_von_mises_mpa": 0.0}], "no readable study", None),
    ([{**SOLVED, "detail": "d"}], "no readable study", None),
    ([{**SOLVED, "peak_von_mises_mpa": None}], "no readable study", None),
])
def test_a_study_is_numbers_or_a_skip_reason_never_both(
        db_url: str, studies: list[dict[str, Any]] | None, note: str, read: list[object] | None) -> None:
    async def scenario() -> None:
        async with bench(db_url, reported("structural"), reported("structural", studies=studies)) as b:
            await b.designed()
            got = json.loads((await b.simulate())[1])
            assert got["studies"] == read and note in got["note"]

    run(scenario())


@pytest.mark.parametrize("change", [
    {"language": "cobol"}, {"roles": ["load_bearing"]}, {"roles": []}, {"max_nodes": 0}, {"budget_s": "40"}, {"extra": 1},
])
def test_sims_json_is_checked_as_it_loads(tmp_path: Path, change: dict[str, object]) -> None:
    good = json.loads(sims.FILE.read_text(encoding="utf-8"))
    path = tmp_path / "sims.json"
    path.write_text(json.dumps({"fea": {**good["fea"], **change}}), encoding="utf-8")
    with pytest.raises(ValueError):
        sims.load(path)


def test_no_profile_is_named_as_a_design_run_is(tmp_path: Path) -> None:
    path = tmp_path / "sims.json"
    path.write_text(json.dumps({DESIGN: json.loads(sims.FILE.read_text(encoding="utf-8"))["fea"]}), encoding="utf-8")
    with pytest.raises(ValueError):
        sims.load(path)


@asynccontextmanager
async def card(url: str, *outputs: Output) -> AsyncGenerator[Bench]:
    """A `bench` whose page can be read: the card also asks for the bench's installs and shadows."""
    async with bench(url, *outputs) as b:
        database = PoolDatabase(url)
        await database.open()
        services.register(Installs, PostgresInstalls(database))
        services.register(Shadows, PostgresShadows(database, load_shadow()))
        try:
            yield b
        finally:
            services.unregister(Installs)
            services.unregister(Shadows)
            await database.close()


def test_the_card_carries_each_simulation_beside_the_design_run(db_url: str) -> None:
    async def scenario() -> None:
        outputs = (reported("structural"), reported("structural", studies=[SOLVED, SKIPPED]))
        async with card(db_url, *outputs) as b:
            await b.designed()
            assert (await detail_of(b.owner, b.id, b"k")).pieces[0].simulations == []
            assert not (await b.simulate())[0]
            await services.get(Workshop).apply(b.owner, b.id, Edit(By(b.owner.person_id), 1, 1, Text("c", "show()")))
            (piece,) = (await detail_of(b.owner, b.id, b"k")).pieces
            (sim,) = piece.simulations
            assert isinstance(sim, PieceStudies)
            assert piece.last_run is not None and piece.last_run.run_id != sim.run.run_id
            assert (sim.profile, sim.run.piece_version, piece.piece_version) == ("fea", 1, 2)
            assert sim.run.run_output is not None and sim.run.run_output.report is not None
            assert [(c.name, c.verdict) for c in sim.run.run_output.report.checks] == [("fit", "fail")]
            assert sim.studies is not None
            assert [s.model_dump() for s in sim.studies] == [
                {"part": "arm", "material": "PLA", "safety_factor_low": 8.0, "safety_factor_high": 9.0,
                 "min_safety_factor": 2.0, "peak_von_mises_mpa": 4.0, "max_deflection_mm": 0.1,
                 "stress_view": "stress_arm.glb"}, SKIPPED]

    run(scenario())


@pytest.mark.parametrize("left", [
    reported("structural", studies=[{**SKIPPED, "safety_factor": 3.0}]), replace(OK, exit_code=1)])
def test_a_simulation_with_no_readable_study_results_carries_no_number(db_url: str, left: Output) -> None:
    async def scenario() -> None:
        async with card(db_url, reported("structural"), left) as b:
            await b.designed()
            await b.simulate()
            (sim,) = (await detail_of(b.owner, b.id, b"k")).pieces[0].simulations
            assert isinstance(sim, PieceStudies) and sim.studies is None

    run(scenario())
