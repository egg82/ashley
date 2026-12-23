"""Wire models for the simulations of a model piece (`BenchPiece.simulations`)."""

from collections.abc import Sequence

from pydantic import BaseModel

from ..runs.model import Run
from ..workshop.fea_report import Solved, studies_of
from ..workshop.sims import FEA
from .bench_run_models import PieceRun, piece_run_of


class SimStudySolved(BaseModel):
    """A study of `part` in `material` that was solved. The part holds between `safety_factor_low` and
    `safety_factor_high` times its load before it yields, and `min_safety_factor` is what the script asked of `low`
    (the check `fea_safety_factor:<part>` judges it). `stress_view` names the stress-coloured mesh among the run's
    artifacts, under `out/`."""

    part: str
    material: str
    safety_factor_low: float
    safety_factor_high: float
    min_safety_factor: float
    peak_von_mises_mpa: float
    max_deflection_mm: float
    stress_view: str


class SimStudySkipped(BaseModel):
    """A study of `part` in `material` that has no number: `skip_reason` says why, `not_asked` for a study the run was
    not asked to solve, and `detail` says it at length."""

    part: str
    material: str
    skip_reason: str
    detail: str


class PieceSimulation(BaseModel):
    """The latest run of a model piece for the simulation `profile`; `run.piece_version` is the version it was of.
    `studies` is null when the run left no study results that can be read, which includes a run that did not finish."""

    profile: str
    run: PieceRun
    studies: list[SimStudySolved | SimStudySkipped] | None


def simulations_of(runs: Sequence[Run], key: bytes = b"") -> list[PieceSimulation]:
    """A piece's stored simulation runs as the wire carries them: those of the profile `fea`, the one whose results
    `PieceSimulation` can say. A run of any other profile is left out."""
    return [_simulation_of(run, key) for run in runs if run.purpose == FEA]


def _simulation_of(run: Run, key: bytes) -> PieceSimulation:
    """A stored simulation run of a bench's piece as the wire shows it, its artifacts' links minted under `key`."""
    found = None if run.output is None else studies_of(run.output)
    studies: list[SimStudySolved | SimStudySkipped] | None = None if found is None else [
        SimStudySolved(part=s.part, material=s.material, safety_factor_low=s.safety_factor.low,
                       safety_factor_high=s.safety_factor.high, min_safety_factor=s.min_safety_factor,
                       peak_von_mises_mpa=s.peak_von_mises_mpa, max_deflection_mm=s.max_deflection_mm,
                       stress_view=s.view) if isinstance(s, Solved)
        else SimStudySkipped(part=s.part, material=s.material, skip_reason=s.skip_reason, detail=s.detail)
        for s in found]
    return PieceSimulation(profile=run.purpose, run=piece_run_of(run, key), studies=studies)
