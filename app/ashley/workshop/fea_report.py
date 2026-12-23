"""The `fea` section of `out/report.json`, as `deploy/cad/ashley_fea.py` writes it: one entry per declared study, either
solved (numbers, `skip_reason` null) or skipped (`skip_reason` and `detail`, no number)."""

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..runs.model import Output
from .model_report import REPORT

NOT_ASKED = "not_asked"
"""The `skip_reason` of a study in a run that asked for no simulation."""


class _Exact(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False, frozen=True)


class Mesh(_Exact):
    nodes: int
    elements: int
    size_mm: float
    mean_thickness_mm: float
    elements_through_thickness: float


class Peak(_Exact):
    point_mm: tuple[float, float, float]
    nearest_named_face: str | None
    distance_to_it_mm: float | None


class SafetyFactor(_Exact):
    low: float
    high: float


class Basis(_Exact):
    strength_across_layers_mpa: tuple[float, float]
    layer_axis: str
    material_source: str
    assumed: tuple[str, ...]
    note: str


class Solved(_Exact):
    part: str
    material: str
    skip_reason: None
    mesh: Mesh
    seconds: float
    peak_von_mises_mpa: float
    peak: Peak
    max_deflection_mm: float
    deflection_at_mm: tuple[float, float, float]
    safety_factor: SafetyFactor
    min_safety_factor: float
    basis: Basis
    view: str


class Skipped(_Exact):
    part: str
    material: str
    skip_reason: str = Field(min_length=1)
    detail: str


class _Section(_Exact):
    studies: tuple[Solved | Skipped, ...]


class _Report(BaseModel):
    fea: _Section | None = None


def studies_of(output: Output) -> tuple[Solved | Skipped, ...] | None:
    """The studies of the report a run that ran to its end with exit 0 left: none for a report with no `fea` section.
    None when there is no such run or report, or the section is not of that shape."""
    text = output.files.get(REPORT)
    if output.outcome != "ran" or output.exit_code != 0 or text is None:
        return None
    try:
        report = _Report.model_validate_json(text)
    except ValidationError:
        return None
    return () if report.fea is None else report.fea.studies
