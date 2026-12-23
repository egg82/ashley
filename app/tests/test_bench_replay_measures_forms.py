"""The bench replay's measures of forms and surfaced rows, over records made as the code makes them: the log's commands and
effects through the codec, and each run through `bench_replay_world.RecordingRuns` from the report the CAD helper
wrote (`cad_models/strap_reference_report.json`)."""

import asyncio
import json
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ashley.evals import bench_replay_measures as m
from ashley.evals.bench_replay_measures import Record
from ashley.evals.bench_replay_snapshot import Command, Said
from ashley.runs.model import Artifact, BenchRun, Output, Run
from ashley.runs.runs import NullRuns
from ashley.tools.bench_replay_world import Finished, RecordingRuns
from ashley.workshop import commands as c
from ashley.workshop.codec import encode_command, encode_effect
from ashley.workshop.model import HER, By, Piece, Place, Text
from bench_run_support import OK

REPORT = (Path(__file__).parent / "cad_models" / "strap_reference_report.json").read_text()
FACTS = json.dumps({"items": [
    {"kind": "choice", "name": "lanyard_form", "label": "Lanyard", "value": "flat strap", "source": "guessed"},
    {"kind": "choice", "name": "colour", "label": "Colour", "value": "black", "source": "guessed"},
    {"name": "strap_width", "value": 20, "unit": "mm", "source": "guessed"}]})
FORM = ("lanyard_form", "flat strap")
COLOUR = ("colour", "black")
WIDTH = ("strap_width", "20 mm")


def logged(seq: int, at: float, command: c.Command, effect: c.Effect, person: bool = False) -> Command:
    return Command(seq, at, person, False, encode_command(command), "accepted", encode_effect(effect))


def added(seq: int, at: float, kind: str, body: str) -> Command:
    piece = Piece(seq, kind, Text(kind, body), 1, Place(seq - 1), seq)
    return logged(seq, at, c.Add(HER, kind, piece.text), c.Added(piece))


def surfaced(seq: int, at: float, *rows: tuple[str, str], person: bool = False) -> Command:
    by = By(1) if person else HER
    shown = tuple(c.ShownRow(*r) for r in rows)
    return logged(seq, at, c.Surfaced(by, 1, shown), c.Shown(1, shown), person)


def ran(seq: int, at: float) -> Command:
    return logged(seq, at, c.Run(HER, 2, 1, "build123d"), c.Ran(2, 1))


class Finishing(NullRuns):
    def __init__(self, seq: int) -> None:
        self.seq = seq

    async def finish(self, run_id: int, output: Output, artifacts: Sequence[Artifact] = ()) -> Run:
        at = datetime(2026, 1, 1, tzinfo=UTC)
        return Run(run_id, 1, None, None, None, "build123d", "", "", {}, at, at, output, BenchRun(1, self.seq, 2, 1))


def finished(seq: int, report: str | None = REPORT) -> Finished:
    recording = RecordingRuns(Finishing(seq))
    asyncio.run(recording.finish(seq, replace(OK, files={} if report is None else {"out/report.json": report})))
    return recording.finished[0]


def changed(**strap: Any) -> str:
    """The captured report with the reference part's fields replaced; a None drops the field."""
    report = json.loads(REPORT)
    made = {**report["parts"][1], **strap}
    report["parts"][1] = {k: v for k, v in made.items() if v is not None}
    return json.dumps(report)


def with_bare_reference() -> str:
    """The captured report with a second reference part, one naming no form."""
    report = json.loads(REPORT)
    report["parts"].append({k: v for k, v in report["parts"][1].items() if k != "form"} | {"name": "clip"})
    return json.dumps(report)


def record(*after: Command, before: tuple[Command, ...] = (), runs: tuple[Finished, ...] = ()) -> Record:
    """Two asks, at 100 and 500, on a bench with a facts piece; `before` then a model added at 200 and `after`."""
    turns = (Said(10, 1, "person", 100, False, None, "x"), Said(20, 1, "person", 500, False, None, "x"))
    log = (added(1, 0, "facts", FACTS), *before, added(2, 200, "model", "m"), *after)
    return Record(turns, log, (), {f.seq: f for f in runs})


def test_the_rows_she_surfaced_are_counted_by_ask_and_kind() -> None:
    got = m.measure(record(surfaced(3, 300, FORM, COLOUR, WIDTH), surfaced(4, 600, WIDTH),
                           surfaced(5, 700, FORM, person=True)))
    assert [a.facts_surfaced for a in got] == [{"number": 1, "choice": 2}, {"number": 1, "choice": 0}]


def test_a_log_with_no_surfaced_leaves_the_rows_unknown() -> None:
    assert [a.facts_surfaced for a in m.measure(record())] == [None, None]


def test_a_surfaced_form_before_the_first_model_change_is_the_form_first() -> None:
    runs = (finished(9),)
    assert m.form_before_model(record(before=(surfaced(3, 150, FORM),), runs=runs)) is True
    assert m.form_before_model(record(before=(surfaced(3, 150, COLOUR, WIDTH),), runs=runs)) is False
    assert m.form_before_model(record(surfaced(3, 300, FORM), runs=runs)) is False
    assert m.form_before_model(record(before=(surfaced(3, 150, FORM, person=True),), runs=runs)) is False


def test_rows_surfaced_first_with_no_report_to_say_which_are_forms_leave_it_unknown() -> None:
    before = (surfaced(3, 150, FORM),)
    assert m.form_before_model(record(before=before)) is None
    assert m.form_before_model(record(before=before, runs=(finished(9, None),))) is None
    assert m.form_before_model(record()) is False


def test_the_first_model_run_says_whether_every_reference_part_names_a_form() -> None:
    later = ran(4, 400)
    assert m.form_declared(record(ran(3, 300), later, runs=(finished(3), finished(4, changed(form=None))))) is True
    assert m.form_declared(record(ran(3, 300), later, runs=(finished(3, changed(form=None)), finished(4)))) is False
    assert m.form_declared(record(ran(3, 300), runs=(finished(3, with_bare_reference()),))) is False


def test_a_form_is_unknown_with_no_run_no_report_or_no_reference_part() -> None:
    assert m.form_declared(record()) is None
    assert m.form_declared(record(ran(3, 300))) is None
    assert m.form_declared(record(ran(3, 300), runs=(finished(3, None),))) is None
    assert m.form_declared(record(ran(3, 300), runs=(finished(3, changed(role="fit", form=None)),))) is None


def test_a_run_recorded_without_its_forms_leaves_it_unknown() -> None:
    old = Finished(3, 2, 1, 0.0, 1.0, "ran", 0, 3, 0, 0, None)
    assert m.form_declared(record(ran(3, 300), runs=(old,))) is None
