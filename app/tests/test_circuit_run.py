"""A circuit run (language `circuit`) over a real database: it starts without the last run's readout, is recorded as a
circuit run, and its readout comes back judged by the app, to her (`bench_run`, `bench_last_run`) and on the wire
(`piece_run_of`), never done while KiCad's rules check reports an error; a Python run that leaves the same file gets
no readout. The readouts are ones the circuit image wrote (`circuit_readouts/`)."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from bench_run_support import OK, Box, world
from ashley import services
from ashley.api.bench_run_models import piece_run_of
from ashley.inference.model import ToolCall
from ashley.runs.runs import Runs
from ashley.tools.bench_run import BenchRunTools
from ashley.workshop.commands import Add, Run
from ashley.workshop.model import By, Owner, Text
from ashley.workshop.run_piece import run_piece
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import household, person, run, scalar

pytestmark = pytest.mark.xfail(strict=True, reason="circuit language not built yet")

READOUTS = Path(__file__).parent / "circuit_readouts"
UNDRIVEN = replace(OK, files={"out/report.json": (READOUTS / "divider_undriven.json").read_text(), "keep.txt": "1"})
CLEAN = replace(OK, files={"out/report.json": (READOUTS / "esp32_board.json").read_text()})
ALL = ("python", "circuit")


def owner(url: str) -> Owner:
    home = household(url)
    return Owner(home, person(url, home))


def circuit(owner: Owner) -> Add:
    return Add(By(owner.person_id), "circuit", Text("divider", "import ashley_circuit as ac"), "medium")


def test_a_circuit_run_starts_without_the_last_readout_and_is_recorded_as_a_circuit_run(db_url: str) -> None:
    alana = owner(db_url)
    box = Box(outputs=[UNDRIVEN], offered=ALL)

    async def scenario() -> None:
        async with world(db_url, box):
            shop = services.get(Workshop)
            bench = await shop.open(alana, "b")
            await shop.apply(alana, bench.id, circuit(alana))
            await run_piece(alana, bench.id, Run(By(alana.person_id), 1, 1, "circuit"))
            await run_piece(alana, bench.id, Run(By(alana.person_id), 1, 1, "circuit"))
            assert dict(box.jobs[1].files) == {"keep.txt": "1"}
            assert box.jobs[1].language == "circuit"
            assert scalar(db_url, "SELECT count(*) FROM code_runs WHERE language = 'circuit'") == 2

    run(scenario())


def test_her_results_and_the_wire_carry_the_readout_and_an_erc_error_is_not_done(db_url: str) -> None:
    alana = owner(db_url)
    conversation = int(scalar(db_url, "INSERT INTO conversations (household_id, kind) VALUES (%s, 'chat') RETURNING id",
                              (alana.household_id,)))
    said = int(scalar(db_url, "INSERT INTO turns (conversation_id, household_id, author, text) "
                              "VALUES (%s, %s, 'person', 'draw it') RETURNING id", (conversation, alana.household_id)))

    async def scenario() -> None:
        async with world(db_url, Box(outputs=[UNDRIVEN, CLEAN], offered=ALL)):
            shop = services.get(Workshop)
            bench = await shop.open(alana, "b")
            await shop.apply(alana, bench.id, circuit(alana))
            tools = BenchRunTools(alana.household_id, alana.person_id, bench.id, conversation, said)
            args = {"piece_id": 1, "base_version": 1, "language": "circuit"}
            ran = json.loads((await tools.call(ToolCall("c1", "bench_run", args))).content)
            last = json.loads((await tools.call(ToolCall("c2", "bench_last_run", {"piece_id": 1}))).content)
            for body in (ran, last):
                assert (body["circuit"]["done"], body["circuit"]["not_done"]) == (False, ["erc_errors"])
                assert body["circuit"]["erc_errors"] == 1 and "report" not in body
            wire = piece_run_of((await services.get(Runs).last_on_bench(alana.household_id, bench.id))[1]).run_output
            assert wire is not None and wire.circuit is not None and wire.report is None
            assert (wire.circuit.done, wire.circuit.not_done, wire.circuit.erc_errors) == (False, ["erc_errors"], 1)
            clean = json.loads((await tools.call(ToolCall("c3", "bench_run", args))).content)
            assert clean["circuit"]["done"] is True and clean["circuit"]["bom"][0]["part"]

    run(scenario())


def test_a_python_run_that_leaves_a_readout_gets_none(db_url: str) -> None:
    alana = owner(db_url)

    async def scenario() -> None:
        async with world(db_url, Box(outputs=[CLEAN], offered=ALL)):
            shop = services.get(Workshop)
            bench = await shop.open(alana, "b")
            await shop.apply(alana, bench.id, Add(By(alana.person_id), "code", Text("c", "print(1)"), "medium"))
            await run_piece(alana, bench.id, Run(By(alana.person_id), 1, 1, "python"))
            wire = piece_run_of((await services.get(Runs).last_on_bench(alana.household_id, bench.id))[1]).run_output
            assert wire is not None and wire.circuit is None

    run(scenario())
