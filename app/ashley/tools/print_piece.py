"""Where a print piece's queue entry stands now, read through the Printing service on every ask. How far along it is comes
from the printers as their cards read them (`glance_reads.printers_now`), and only while the printer says the print it is
on is this entry's (`PrintJob.run`), so a printer's next print is never shown as this one."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from .. import services
from ..printing.model import JobState, NotConnected, PrintingFailed, PrintingUnavailable
from ..printing.printing import Printing
from ..workshop.print_piece import PrintRef
from .glance_reads import card_of, printers_now

State = Literal[JobState, "not_found", "unreachable", "refused"]
SETTLED: frozenset[State] = frozenset({"finished", "failed", "cancelled", "skipped", "not_found"})
"""The states that do not change, so nothing asks again while the card stays open."""


@dataclass(frozen=True)
class Shown:
    """`not_found`: the queue has no such entry (removed, or no printing manager). `unreachable`: the manager or the
    household's connections could not be read. `refused`: it turned the household's key away. `printer` is the printer
    while it prints this entry, as its card shows it (`glance_reads.card_of`), else None."""

    state: State
    print_name: str | None = None
    printer_name: str | None = None
    printer: Mapping[str, object] | None = None
    ended_at: datetime | None = None


async def shown(household_id: int, ref: PrintRef) -> Shown:
    try:
        job = await services.get(Printing).job(household_id, ref.print)
    except NotConnected:
        return Shown("not_found")
    except PrintingUnavailable:
        return Shown("unreachable")
    except PrintingFailed as e:
        return Shown("refused" if e.reason == "refused" else "unreachable")
    if job is None or job.queued_at != ref.queued_at:
        return Shown("not_found")
    printer = None
    if job.state == "printing" and job.run is not None:
        printer = next((p for p in await printers_now(household_id) or ()
                        if p.id == job.printer_id and p.run == job.run), None)
    return Shown(job.state, job.name, job.printer_name, None if printer is None else card_of(printer), job.ended_at)
