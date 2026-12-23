"""Wire models for a print piece (`api.print_piece`)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from .house_models import HousePrinter


class PrintShown(BaseModel):
    """A print piece as it stands now. `state`: `queued` (waiting to be started), `printing`, `finished`, `failed`,
    `cancelled`, `skipped`, `not_found` (the print queue has no such entry), `unreachable` (the print service could not
    be read) or `refused` (it turned the household's key away). `print_name` and `printer_name` are null when the service
    gives none. `printer` is the printer while it prints this entry, with how far along it is; null otherwise. `ended_at`
    is when the print ended, as the service states it. `again_ms`: how long the page waits before it asks again, 0 for a
    state that will not change."""

    model_config = ConfigDict(extra="forbid")

    state: Literal["queued", "printing", "finished", "failed", "cancelled", "skipped", "not_found", "unreachable",
                   "refused"]
    print_name: str | None = None
    printer_name: str | None = None
    printer: HousePrinter | None = None
    ended_at: datetime | None = None
    again_ms: int
