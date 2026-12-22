"""The parts a model piece's latest run reported (`workshop.model_report`), by name: what `bench_point` may point at."""

from .. import services
from ..runs.runs import Runs
from ..workshop.model import Owner
from ..workshop.model_report import report_of


async def part_names(owner: Owner, bench_id: int, piece_id: int) -> tuple[str, ...]:
    """The names of the parts in the report of piece `piece_id`'s latest run, in the report's order; empty when it has
    no run, or its latest left no report. Raises RunsUnavailable."""
    run = (await services.get(Runs).last_on_bench(owner.household_id, bench_id)).get(piece_id)
    report = None if run is None or run.output is None else report_of(run.output, run.files)
    return () if report is None else tuple(p.name for p in report.parts)
