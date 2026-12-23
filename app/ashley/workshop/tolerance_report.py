"""The `tolerance` section of `out/report.json`, as `deploy/cad/ashley_tolerance.py` writes it: the script run again at
each corner (each combination of ends) of the ranges it read as the object's own sizes, each check compared by name with
the run at the middle values; or why no corner was run (`skip_reason` and `detail`, no check). `judged` is the app's
verdict on each check, which the section's own `holds` never raises."""

from collections.abc import Set
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from ..runs.model import Output
from .report_section import Exact, report_text

FitVerdict = Literal["pass", "fail", "unfinished", "unconfirmed"]

At = dict[str, float]
"""One corner: the value each varied name had."""


class Range(Exact):
    """A measurement that was varied, from `low` to `high`; `guessed` when its row is a guess."""

    name: str
    low: float
    high: float
    guessed: bool


class NotBuilt(Exact):
    at: At
    error: str


class Compared(Exact):
    """One check any run made. `middle` is whether it held at the middle values, None when that run did not make it."""

    name: str
    rests_on: tuple[str, ...]
    middle: bool | None
    holds: bool
    fails_at: tuple[At, ...]
    fails_total: int
    absent_at: tuple[At, ...]
    absent_total: int


class _Common(Exact):
    varied: tuple[Range, ...]
    exact: tuple[str, ...]
    unvaried: tuple[str, ...]
    corners: int
    built: int
    not_built: tuple[NotBuilt, ...]
    not_built_total: int
    over_time: tuple[At, ...]
    over_time_total: int


class Fitted(_Common):
    """The corners were run: `built` of `corners`. `unvaried` names were read as sizes at a corner alone."""

    skip_reason: None
    detail: None
    checks: tuple[Compared, ...]


class NotFitted(_Common):
    skip_reason: Literal["nothing_ranged", "too_many_corners"]
    detail: str = Field(min_length=1)
    checks: tuple[()]


class _Report(BaseModel):
    tolerance: Fitted | NotFitted | None = None


def fit_of(output: Output) -> Fitted | NotFitted | None:
    """The fit of the report a tolerance run that ran to its end with exit 0 left. None when there is no such run or
    report, or it has no `tolerance` section of that shape."""
    text = report_text(output)
    if text is None:
        return None
    try:
        return _Report.model_validate_json(text).tolerance
    except ValidationError:
        return None


@dataclass(frozen=True)
class Judged:
    """The app's verdict on one check of a fit. `fail`: it does not hold at the middle values (`fails_middle`) or at a
    corner. `unfinished`: nothing failed, but it was not shown to hold at every corner. `unconfirmed`: it holds at every
    corner and a range that was varied, or something it rests on, is a guess."""

    name: str
    verdict: FitVerdict
    rests_on: tuple[str, ...]
    fails_middle: bool
    fails_at: tuple[At, ...]
    fails_total: int
    absent_total: int


def judged(fit: Fitted | NotFitted, sure: Set[str]) -> tuple[Judged, ...]:
    """`fit`'s checks, judged; `sure` names the run's confirmed facts."""
    if isinstance(fit, NotFitted):
        return ()
    whole = fit.built == fit.corners and not fit.unvaried
    guessed = any(r.guessed for r in fit.varied)
    found: list[Judged] = []
    for check in fit.checks:
        verdict: FitVerdict = "pass"
        if check.middle is False or check.fails_total:
            verdict = "fail"
        elif not (whole and check.middle and check.holds and not check.absent_total):
            verdict = "unfinished"
        elif guessed or any(name not in sure for name in check.rests_on):
            verdict = "unconfirmed"
        found.append(Judged(check.name, verdict, check.rests_on, check.middle is False, check.fails_at,
                            check.fails_total, check.absent_total))
    return tuple(found)
