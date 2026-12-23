"""A print on a project (a `print` piece, `ashley.workshop.print_piece`), for the bench's own person: where its queue
entry stands now (`channels.print_piece`). The entry is read from the stored piece, so a page never names one, and the
printers are read as any signed-in person of the household reads them (`GET /api/house/printers`), on every request. It
only reads: nothing here starts, pauses or cancels a print."""

import logging
from typing import Any

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse

from .. import logs, services
from ..channels import print_piece
from ..live.live import load as live_config
from ..workshop.print_piece import reference_of
from ..workshop.workshop import BenchNotFound, Workshop, WorkshopError
from .benches import BENCH_ERRORS, not_found, owner_of, unavailable
from .house_models import HousePrinter
from .models import ErrorResponse
from .person import Person
from .print_piece_models import PrintShown

router = APIRouter()
CONFIG = live_config()
log = logging.getLogger("ashley.api")
_ERRORS: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "`unauthorized`: no live session"}, **BENCH_ERRORS,
    404: {"model": ErrorResponse, "description": "`not_found`: no print piece of this person's has that id"},
    503: {"model": ErrorResponse, "description": "`unavailable`: the bench cannot be read"}}


@router.get("/api/benches/{bench_id}/pieces/{piece_id}/print", response_model=PrintShown, responses=_ERRORS)
async def piece_print(signed_in: Person, bench_id: int, piece_id: int, response: Response) -> PrintShown | JSONResponse:
    """200 `PrintShown`, whatever the print service answered; 401 `unauthorized`; 404 `not_found`; 503 `unavailable`."""
    owner = owner_of(signed_in)
    try:
        view = await services.get(Workshop).read(owner, bench_id)
    except BenchNotFound:
        return not_found()
    except WorkshopError:
        return unavailable()
    piece = next((p for p in (*view.pieces, *view.shelf) if p.id == piece_id and p.kind == "print"), None)
    ref = None if piece is None else reference_of(piece.text.body)
    if ref is None:
        return not_found()
    got = await print_piece.shown(owner.household_id, ref)
    response.headers["Cache-Control"] = "no-store"
    logs.info(log, "print.piece", person=owner.person_id, bench=bench_id, piece=piece_id, state=got.state)
    again = 0 if got.state in print_piece.SETTLED else int(CONFIG.piece_check_s * 1000)
    return PrintShown(state=got.state, print_name=got.print_name, printer_name=got.printer_name,
                      printer=None if got.printer is None else HousePrinter.model_validate(got.printer), ended_at=got.ended_at, again_ms=again)
