"""The bench replay measures a circuit run as it measures a model run (`bench_replay_world.RecordingRuns`): its readout
counts as three checks (the rules check, the connectivity, the SPICE values) of which those in `not_done` failed, with
no overlaps, so `failed_checks_final` and the clean-run test read a circuit too. The circuit case
(`ashley/evals/bench_cases/circuit-esp32`) is a snapshot the replay loads: one ask on an empty electronics bench."""

import asyncio
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from bench_run_support import OK
from ashley.evals import bench_replay_snapshot
from ashley.runs.model import Artifact, BenchRun, Language, Output, Run
from ashley.runs.runs import NullRuns
from ashley.tools.bench_replay_world import RecordingRuns

READOUTS = Path(__file__).parent / "circuit_readouts"
CASE = Path(__file__).resolve().parents[1] / "ashley" / "evals" / "bench_cases" / "circuit-esp32"


class Finishing(NullRuns):
    def __init__(self, language: Language) -> None:
        self.language: Language = language

    async def finish(self, run_id: int, output: Output, artifacts: Sequence[Artifact] = ()) -> Run:
        at = datetime(2026, 1, 1, tzinfo=UTC)
        return Run(run_id, 1, None, None, None, self.language, "", "", {}, at, at, output, BenchRun(1, 2, 3, 1))


def recorded(readout: str, language: Language = "circuit") -> tuple[int | None, int | None, int | None]:
    recording = RecordingRuns(Finishing(language))
    output = replace(OK, files={"out/report.json": (READOUTS / readout).read_text()})
    asyncio.run(recording.finish(7, output))
    (done,) = recording.finished
    return done.checks, done.failed, done.overlaps


@pytest.mark.xfail(strict=True, reason="the replay does not read circuits yet")
def test_a_circuit_with_an_erc_error_is_one_failed_check_of_three() -> None:
    assert recorded("divider_undriven.json") == (3, 1, 0)


@pytest.mark.xfail(strict=True, reason="the replay does not read circuits yet")
def test_a_clean_circuit_has_no_failed_check() -> None:
    assert recorded("esp32_board.json") == (3, 0, 0)


def test_a_model_run_leaving_a_circuit_readout_has_no_report() -> None:
    assert recorded("esp32_board.json", "build123d") == (None, None, None)


@pytest.mark.xfail(strict=True, reason="no circuit case yet")
def test_the_circuit_case_is_one_ask_on_an_empty_electronics_bench() -> None:
    snapshot, files = bench_replay_snapshot.load(CASE)
    assert (snapshot.work, snapshot.commands, files) == ("electronics", (), {})
    (ask,) = snapshot.asks()
    assert ask.author == "person" and ask.id == snapshot.from_turn
