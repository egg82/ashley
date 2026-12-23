"""What reading a section of `out/report.json` that a simulation writes takes: the report of a run that ran to its end,
and a model that accepts that shape and no other."""

from pydantic import BaseModel, ConfigDict

from ..runs.model import Output
from .model_report import REPORT


class Exact(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False, frozen=True)


def report_text(output: Output) -> str | None:
    """The report a run that ran to its end with exit 0 left; None for any other run or one that left none."""
    return output.files.get(REPORT) if output.outcome == "ran" and output.exit_code == 0 else None
