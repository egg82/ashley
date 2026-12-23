"""A simulation is a run of a piece for a purpose of its own, and no reader takes it for the design run. Each scenario
makes a design run, then a later simulation of the same piece that left another part, file and output, and reads."""

import json
import struct
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace

from bench_run_support import OK, Box, code, world
from ashley import services
from ashley.errands.bench_job_model import Named
from ashley.files.memory import MemoryStore
from ashley.files.store import ObjectStore
from ashley.inference.model import ToolCall
from ashley.runs.model import DESIGN, Output
from ashley.runs.runs import Runs
from ashley.tools import bench_outcomes
from ashley.tools.bench_files import BenchFileTools
from ashley.tools.bench_job_parts import parts
from ashley.tools.bench_parts import part_names
from ashley.tools.bench_replay_world import RecordingRuns
from ashley.tools.bench_run import BenchRunTools
from ashley.workshop.codec import decode_command, encode_command
from ashley.workshop.commands import Run
from ashley.workshop.model import By, Owner
from ashley.workshop.run_piece import Asked, run_piece
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import household, person, run, scalar

SIM = "fea"
GLB = b"glTF" + struct.pack("<I", 2) + b"\0" * 24


def left(name: str) -> Output:
    """A finished model run whose part, output, file and artifact are all called `name`."""
    report = {"unit": "mm", "parts": [{"name": name, "volume": 9.0, "bbox": {"min": [0, 0, 0], "max": [4, 3, 1]}}],
              "triangles": 12, "checks": []}
    return replace(OK, stdout=name, files={"out/report.json": json.dumps(report), "note.txt": name},
                   artifacts={f"out/{name}.glb": GLB})


@dataclass
class Bench:
    owner: Owner
    id: int
    box: Box

    async def ran(self, purpose: str = DESIGN, asked: Asked | None = None) -> int:
        got = await run_piece(self.owner, self.id, Run(By(None), 1, 1, "build123d", purpose), asked)
        assert got.finished is not None
        return got.finished.run_id


@asynccontextmanager
async def simulated(url: str, *outputs: Output) -> AsyncGenerator[Bench]:
    """A bench whose piece 1 plays `outputs` in turn; with none, one that made a design run and then a simulation."""
    home = household(url)
    owner = Owner(home, person(url, home))
    box = Box(outputs=list(outputs) or [left("design"), left("sim")], offered=("python", "build123d"))
    async with world(url, box):
        services.register(ObjectStore, MemoryStore())
        try:
            shop = services.get(Workshop)
            bench = Bench(owner, (await shop.open(owner, "b")).id, box)
            await shop.apply(owner, bench.id, code(owner))
            if not outputs:
                await bench.ran()
                await bench.ran(SIM)
            yield bench
        finally:
            services.unregister(ObjectStore)


def kept(url: str) -> list[tuple[int, str]]:
    rows = json.loads(str(scalar(url, "SELECT json_agg(json_build_array(id, purpose) ORDER BY id)::text FROM code_runs", ())))
    return [(int(i), str(p)) for i, p in rows]


def test_the_latest_run_is_the_design_run_and_the_simulation_is_beside_it(db_url: str) -> None:
    async def scenario() -> None:
        async with simulated(db_url) as b:
            runs = services.get(Runs)
            last = (await runs.last_on_bench(b.owner.household_id, b.id))[1]
            assert last.output is not None and (last.purpose, last.output.stdout) == (DESIGN, "design")
            (sim,) = (await runs.sims_on_bench(b.owner.household_id, b.id))[1]
            assert sim.output is not None and (sim.purpose, sim.output.stdout) == (SIM, "sim")
            assert await runs.sims_on_bench(b.owner.household_id + 1, b.id) == {}

    run(scenario())


def test_neither_purposes_runs_prune_the_others(db_url: str) -> None:
    async def scenario() -> None:
        async with simulated(db_url, left("x")) as b:
            await b.ran()
            design = await b.ran()
            await b.ran(SIM)
            sim = await b.ran(SIM)
            assert kept(db_url) == [(design, DESIGN), (sim, SIM)]
            later = await b.ran()
            assert kept(db_url) == [(sim, SIM), (later, DESIGN)]

    run(scenario())


def test_the_next_run_starts_with_the_files_the_design_run_left(db_url: str) -> None:
    async def scenario() -> None:
        async with simulated(db_url) as b:
            await b.ran()
            assert b.box.jobs[1].files["note.txt"] == "design" and b.box.jobs[2].files["note.txt"] == "design"

    run(scenario())


def test_her_tools_read_the_design_run(db_url: str) -> None:
    async def scenario() -> None:
        async with simulated(db_url) as b:
            home, who = b.owner.household_id, b.owner.person_id
            told = json.loads((await BenchRunTools(home, who, b.id).call(ToolCall("l", "bench_last_run", {"piece_id": 1}))).content)
            assert told["stdout"] == "design" and [a["name"] for a in told["artifacts"]] == ["out/design.glb"]
            assert await part_names(b.owner, b.id, 1) == ("design",)
            handed = await parts(b.owner, b.id, (Named(1, True),))
            assert "design" in [p.text for p in handed] and "sim" not in [p.text for p in handed]
            assert [p.file.name for p in handed if p.file is not None] == ["out/design.glb"]
            made = await BenchFileTools(home, who, b.id).call(ToolCall("f", "bench_add_file", {"name": "log.txt", "from_piece": 1}))
            assert json.loads(made.content)["size"] == len("design")

    run(scenario())


def test_the_outcome_measures_count_the_design_runs_of_a_talk(db_url: str) -> None:
    async def scenario() -> None:
        async with simulated(db_url, left("x")) as b:
            home = b.owner.household_id
            talk = int(scalar(db_url, "INSERT INTO conversations (household_id, kind) VALUES (%s, 'chat') RETURNING id", (home,)))
            turn = int(scalar(db_url, "INSERT INTO turns (conversation_id, household_id, author, text) "
                                      "VALUES (%s, %s, 'person', 't') RETURNING id", (talk, home)))
            await b.ran(DESIGN, Asked(talk, turn, "a"))
            await b.ran(SIM, Asked(talk, turn, "b"))
            _, runs, _ = await bench_outcomes.rows_of(db_url, talk)
            assert len(runs) == 1
            assert await services.get(Runs).bench_runs_in_turn(home, turn) == 2

    run(scenario())


def test_a_replay_records_the_design_run_alone(db_url: str) -> None:
    async def scenario() -> None:
        async with simulated(db_url, left("x")) as b:
            recording = RecordingRuns(services.get(Runs))
            services.register(Runs, recording)
            await b.ran()
            await b.ran(SIM)
            assert len(recording.finished) == 1
            assert len((await recording.sims_on_bench(b.owner.household_id, b.id))[1]) == 1

    run(scenario())


def test_the_log_keeps_what_a_run_was_for_and_a_design_run_is_logged_as_before() -> None:
    sim, design = Run(By(None), 1, 2, "build123d", SIM), Run(By(None), 1, 2, "build123d")
    assert decode_command(encode_command(sim), By(None)) == sim and decode_command(encode_command(design), By(None)) == design
    assert "purpose" not in encode_command(design)
