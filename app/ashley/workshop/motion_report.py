"""The `motion` section of `out/report.json`, as `deploy/cad/ashley_motion.py` writes it: one entry per declared motion,
either solved (`skip_reason` null and what was found at its positions) or skipped (`skip_reason` and `detail`, nothing
found). Only the `steps + 1` positions of a solved motion were looked at: between two of them a point moves up to
`largest_step_mm` and a part turns up to `largest_step_deg`."""

from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from ..runs.model import Output
from .report_section import Exact, report_text


class Overlap(Exact):
    """Parts `a` and `b` share volume at positions from `first` to `last`, `volume_mm3` at most, at position `at`;
    `drawn_volume_mm3` is what they share where they are drawn."""

    a: str
    b: str
    first: float
    last: float
    volume_mm3: float
    at: float
    drawn_volume_mm3: float


class Clearance(Exact):
    """The smallest gap between two parts that never share volume, and the position it is at."""

    a: str
    b: str
    mm: float
    at: float


class Moved(Exact):
    name: str
    parts: tuple[str, ...]
    skip_reason: None
    steps: int
    span: tuple[float, float]
    largest_step_mm: float
    largest_step_deg: float
    overlaps: tuple[Overlap, ...]
    clearance: Clearance | None
    clearance_skipped: Literal["over_time"] | None
    seconds: float


class Unmoved(Exact):
    name: str
    parts: tuple[str, ...]
    skip_reason: str = Field(min_length=1)
    detail: str


class _Section(Exact):
    motions: tuple[Moved | Unmoved, ...]


class _Report(BaseModel):
    motion: _Section | None = None


def motions_of(output: Output) -> tuple[Moved | Unmoved, ...] | None:
    """The motions of the report a run that ran to its end with exit 0 left: none for a report with no `motion` section.
    None when there is no such run or report, or the section is not of that shape."""
    text = report_text(output)
    if text is None:
        return None
    try:
        report = _Report.model_validate_json(text)
    except ValidationError:
        return None
    return () if report.motion is None else report.motion.motions
