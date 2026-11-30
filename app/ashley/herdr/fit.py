"""Whether a machine's live report (`MachineReport`) has what a job needs. A field the bridge could not read, and a
report there is none of (a bridge older than the report, or one that did not answer), is `unknown`, never `lacks`: a
machine that cannot say is not a machine that has nothing. A need any field shows missing is `lacks`, whatever else
is unknown."""

from dataclasses import dataclass
from typing import Literal

from .model import MachineReport

Fit = Literal["fits", "lacks", "unknown"]


@dataclass(frozen=True)
class Needs:
    """What a job needs of a machine: each of `tools` among those its bridge found on PATH (only the names in the
    bridge's `bench_tools` are looked for), each USB `vendor:product` id in `usb` plugged in, a GPU when `gpu`, and at
    least `memory_mb` of memory in total."""

    tools: tuple[str, ...] = ()
    usb: tuple[str, ...] = ()
    gpu: bool = False
    memory_mb: int | None = None

    @property
    def stated(self) -> bool:
        return bool(self.tools or self.usb or self.gpu or self.memory_mb is not None)


def fit(report: MachineReport | None, needs: Needs) -> Fit:
    if not needs.stated:
        return "fits"
    if report is None:
        return "unknown"
    checks: list[bool | None] = []
    if needs.tools:
        checks.append(set(needs.tools) <= set(report.tools))
    if needs.usb:
        checks.append(None if report.usb is None else set(needs.usb) <= {u.id for u in report.usb})
    if needs.gpu:
        checks.append(None if report.gpus is None else bool(report.gpus))
    if needs.memory_mb is not None:
        total = report.memory_total_mb
        checks.append(None if total is None else total >= needs.memory_mb)
    if False in checks:
        return "lacks"
    return "unknown" if None in checks else "fits"
