"""Wire models for the simulations of a model piece (`BenchPiece.simulations`): the weak-points studies of an `fea` run
or the motions of a `motion` run, told apart by `profile`."""

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel

from ..runs.model import Run
from ..workshop.fea_report import Solved, studies_of
from ..workshop.motion_report import Moved, Unmoved, motions_of
from ..workshop.sims import FEA, MOTION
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


class SimHit(BaseModel):
    """Parts `a` and `b` share volume at positions of the motion from `from_share` to `to_share` of the way through it
    (0 is where it starts, 1 where it ends), though not necessarily at every one between. `as_drawn` is true when they
    also share volume where they are drawn."""

    a: str
    b: str
    from_share: float
    to_share: float
    as_drawn: bool


class SimGap(BaseModel):
    """The smallest gap between two parts that never share volume (0 where they touch), and how far through the motion
    it is (`at_share`, 0 to 1)."""

    a: str
    b: str
    gap_mm: float
    at_share: float


class SimMotionSolved(BaseModel):
    """A declared motion that was swept, looking only at the positions at its steps. `hits` has an entry per pair of
    parts that shares volume at any of them (the check `motion_overlap:<motion>` judges it). `gap` is over the other
    pairs, null when there is none or the run's time ran out before it was measured."""

    motion: str
    hits: list[SimHit]
    gap: SimGap | None


class SimMotionSkipped(BaseModel):
    """A declared motion with no answer: `skip_reason` says why and `detail` says it at length."""

    motion: str
    skip_reason: str
    detail: str


class PieceStudies(BaseModel):
    """The latest weak-points run of a model piece; `run.piece_version` is the version it was of. `studies` is null when
    the run left no study results that can be read, which includes a run that did not finish."""

    profile: Literal["fea"]
    run: PieceRun
    studies: list[SimStudySolved | SimStudySkipped] | None


class PieceMotions(BaseModel):
    """The latest motion run of a model piece; `run.piece_version` is the version it was of. `motions` is null when the
    run left no motion results that can be read, which includes a run that did not finish."""

    profile: Literal["motion"]
    run: PieceRun
    motions: list[SimMotionSolved | SimMotionSkipped] | None


PieceSimulation = PieceStudies | PieceMotions


def simulations_of(runs: Sequence[Run], key: bytes = b"") -> list[PieceSimulation]:
    """A piece's stored simulation runs as the wire carries them, their artifacts' links minted under `key`. A run of a
    profile no model here can say is left out."""
    found: list[PieceSimulation] = []
    for run in runs:
        if run.purpose == FEA:
            found.append(PieceStudies(profile="fea", run=piece_run_of(run, key), studies=_studies_of(run)))
        elif run.purpose == MOTION:
            found.append(PieceMotions(profile="motion", run=piece_run_of(run, key), motions=_motions_of(run)))
    return found


def _studies_of(run: Run) -> list[SimStudySolved | SimStudySkipped] | None:
    found = None if run.output is None else studies_of(run.output)
    return None if found is None else [
        SimStudySolved(part=s.part, material=s.material, safety_factor_low=s.safety_factor.low,
                       safety_factor_high=s.safety_factor.high, min_safety_factor=s.min_safety_factor,
                       peak_von_mises_mpa=s.peak_von_mises_mpa, max_deflection_mm=s.max_deflection_mm,
                       stress_view=s.view) if isinstance(s, Solved)
        else SimStudySkipped(part=s.part, material=s.material, skip_reason=s.skip_reason, detail=s.detail)
        for s in found]


def _motions_of(run: Run) -> list[SimMotionSolved | SimMotionSkipped] | None:
    found = None if run.output is None else motions_of(run.output)
    return None if found is None else [_motion_of(m) for m in found]


def _motion_of(found: Moved | Unmoved) -> SimMotionSolved | SimMotionSkipped:
    """A motion's positions are numbers its script chose, so each goes out as its share of the way through `span`."""
    if isinstance(found, Unmoved):
        return SimMotionSkipped(motion=found.name, skip_reason=found.skip_reason, detail=found.detail)
    start, end = found.span

    def share(x: float) -> float:
        return 0.0 if end == start else (x - start) / (end - start)

    gap = found.clearance
    return SimMotionSolved(
        motion=found.name,
        hits=[SimHit(a=o.a, b=o.b, from_share=share(o.first), to_share=share(o.last), as_drawn=o.drawn_volume_mm3 > 0)
              for o in found.overlaps],
        gap=None if gap is None else SimGap(a=gap.a, b=gap.b, gap_mm=gap.mm, at_share=share(gap.at)))
