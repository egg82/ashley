"""Wire models for the simulations of a model piece (`BenchPiece.simulations`): the weak-points studies of an `fea` run
the motions of a `motion` run or the fit of a `tolerance` run, told apart by `profile`."""

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel

from ..runs.model import Run
from ..workshop.facts import Measurement, items_of
from ..workshop.facts_file import NAME as FACTS
from ..workshop.fea_report import Solved, studies_of
from ..workshop.model_report import confirmed_names
from ..workshop.motion_report import Moved, Unmoved, motions_of
from ..workshop.sims import FEA, MOTION, TOLERANCE
from ..workshop.tolerance_report import At, FitVerdict, Fitted, NotFitted, fit_of, judged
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


class SimFitRange(BaseModel):
    """A measurement the fit varied, from `low` to `high` in `unit`; `guessed` when it is a guess."""

    name: str
    low: float
    high: float
    unit: str
    guessed: bool


class SimFitValue(BaseModel):
    name: str
    at_value: float
    unit: str


class SimFitCheck(BaseModel):
    """The app's verdict on one check over the ends of every range. `fail`: it does not hold at the middle sizes
    (`fails_middle`) or at a combination of ends. `unfinished`: nothing failed, but it was not shown to hold at every
    one. `unconfirmed`: it holds at every one and rests on a guess. `fails_at` lists the sizes of the first combinations
    it fails at, of `fails_total`."""

    check: str
    fit_verdict: FitVerdict
    fails_middle: bool
    fails_at: list[list[SimFitValue]]
    fails_total: int


class SimFitRun(BaseModel):
    """A fit whose combinations of ends (`corners`) were run: `built` of them could be, `not_built_total` raised and
    `over_time_total` were not reached. `unvaried` names measurements read at one combination alone, so not varied."""

    ranges: list[SimFitRange]
    unvaried: list[str]
    corners: int
    built: int
    not_built_total: int
    over_time_total: int
    fit_checks: list[SimFitCheck]


class SimFitSkipped(BaseModel):
    """A fit with no answer: `skip_reason` is `nothing_ranged` or `too_many_corners`."""

    skip_reason: str
    ranges: list[SimFitRange]
    corners: int


class PieceFit(BaseModel):
    """The latest tolerance run of a model piece; `run.piece_version` is the version it was of. `fit` is null when the
    run left no fit that can be read, which includes a run that did not finish."""

    profile: Literal["tolerance"]
    run: PieceRun
    fit: SimFitRun | SimFitSkipped | None


PieceSimulation = PieceStudies | PieceMotions | PieceFit


def simulations_of(runs: Sequence[Run], key: bytes = b"") -> list[PieceSimulation]:
    """A piece's stored simulation runs as the wire carries them, their artifacts' links minted under `key`. A run of a
    profile no model here can say is left out."""
    found: list[PieceSimulation] = []
    for run in runs:
        if run.purpose == FEA:
            found.append(PieceStudies(profile="fea", run=piece_run_of(run, key), studies=_studies_of(run)))
        elif run.purpose == MOTION:
            found.append(PieceMotions(profile="motion", run=piece_run_of(run, key), motions=_motions_of(run)))
        elif run.purpose == TOLERANCE:
            found.append(PieceFit(profile="tolerance", run=piece_run_of(run, key), fit=_fit_of(run)))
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


def _fit_of(run: Run) -> SimFitRun | SimFitSkipped | None:
    """Units come from the facts the run started with."""
    fit = None if run.output is None else fit_of(run.output)
    if fit is None:
        return None
    facts = items_of(run.files.get(FACTS, "")) or ()
    units = {m.name: m.unit for m in facts if isinstance(m, Measurement)}
    ranges = [SimFitRange(name=r.name, low=r.low, high=r.high, unit=units.get(r.name, ""), guessed=r.guessed)
              for r in fit.varied]
    if isinstance(fit, NotFitted):
        return SimFitSkipped(skip_reason=fit.skip_reason, ranges=ranges, corners=fit.corners)
    return SimFitRun(ranges=ranges, unvaried=list(fit.unvaried), corners=fit.corners, built=fit.built,
                     not_built_total=fit.not_built_total, over_time_total=fit.over_time_total,
                     fit_checks=_fit_checks(fit, run, units))


def _fit_checks(fit: Fitted, run: Run, units: dict[str, str]) -> list[SimFitCheck]:
    def sizes(at: At) -> list[SimFitValue]:
        return [SimFitValue(name=name, at_value=value, unit=units.get(name, "")) for name, value in at.items()]

    return [SimFitCheck(check=c.name, fit_verdict=c.verdict, fails_middle=c.fails_middle,
                        fails_at=[sizes(at) for at in c.fails_at], fails_total=c.fails_total)
            for c in judged(fit, confirmed_names(run.files))]
