"""What a model or circuit run adds to the result she is given: the binary files it made (by name, type and size, no
link, since her tools hold no link key and a link lasts minutes; the person's page has the downloads) and its report with
the app's verdict on each check, or a circuit's readout with the app's verdict. Nothing for a run that has none, so any
other run's result is unchanged."""

from collections.abc import Mapping, Sequence
from dataclasses import asdict

from ..runs.model import Artifact, Output
from ..workshop.circuit_report import readout_of
from ..workshop.fea_report import NOT_ASKED, studies_of
from ..workshop.model_report import report_of
from ..workshop.motion_report import motions_of
from ..workshop.rules import MODEL_LANGUAGE
from ..workshop.sims import FEA, MOTION


def extras(artifacts: Sequence[Artifact], output: Output, inputs: Mapping[str, str], language: str) -> dict[str, object]:
    """`artifacts` and `report` for the result of a run in `language` with `output`, started with `inputs`, and `circuit`,
    the readout of a circuit run with its verdict (`done`, `not_done`), and `simulation`, one line naming what a
    model run declared and was not asked for: the parts of its studies and its motions; empty when it left none of them."""
    found: dict[str, object] = {}
    if artifacts:
        found["artifacts"] = [{"name": a.name, "media_type": a.media_type, "size_bytes": a.size} for a in artifacts]
    if language == "circuit":
        readout = readout_of(output)
        if readout is not None:
            found["circuit"] = {**asdict(readout), "done": readout.done}
        return found
    report = report_of(output, inputs)
    if report is not None:
        found["report"] = asdict(report)
    unasked = _unasked(output) if language == MODEL_LANGUAGE else []
    if unasked:
        found["simulation"] = f"declared and not asked for: {' and '.join(unasked)}; bench_simulate runs what is declared"
    return found


def _unasked(output: Output) -> list[str]:
    parts = [s.part for s in studies_of(output) or () if s.skip_reason == NOT_ASKED]
    motions = [m.name for m in motions_of(output) or () if m.skip_reason == NOT_ASKED]
    return [*([f"a study of {', '.join(parts)} (profile {FEA})"] if parts else []),
            *([f"the motion {', '.join(motions)} (profile {MOTION})"] if motions else [])]
