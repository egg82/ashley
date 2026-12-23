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
from ..workshop.rules import MODEL_LANGUAGE


def extras(artifacts: Sequence[Artifact], output: Output, inputs: Mapping[str, str], language: str) -> dict[str, object]:
    """`artifacts` and `report` for the result of a run in `language` with `output`, started with `inputs`, and `circuit`,
    the readout of a circuit run with its verdict (`done`, `not_done`), and `simulation`, one line naming the parts of a
    model run whose declared study was not asked for; empty when it left none of them."""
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
    studies = studies_of(output) if language == MODEL_LANGUAGE else None
    unasked = [s.part for s in studies or () if s.skip_reason == NOT_ASKED]
    if unasked:
        found["simulation"] = f"a study of {', '.join(unasked)} was declared and not asked for: bench_simulate solves it"
    return found
