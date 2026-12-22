"""A person's change made as a new version of a piece (`workshop.new_version`): the old piece stays as it was, and the
new one, linked `version_of` it, carries the person's turn when the change was sent from a chat (`api.bench_turns`).
The in-place Edit (`POST /api/benches/{id}/commands`) stays for the bench page."""

from typing import Annotated, Literal

from fastapi import APIRouter, Path
from fastapi.responses import JSONResponse

from ..chats.chats import ChatsUnavailable
from ..workshop.model import Text
from ..workshop.new_version import Untried, add_version
from ..workshop.workshop import BenchClosed, BenchNotFound, WorkshopUnavailable
from .bench_turns import NOT_YOURS, TurnId, by_of
from .bench_version_models import NewVersionRequest
from .benches import BENCH_ERRORS, RULES, WRITE_ERRORS, not_found, owner_of, unavailable
from .models import ErrorResponse
from .person import Person
from .workshop_models import CommandApplied, CommandRefused

router = APIRouter()


_UNTRIED: dict[Untried, str] = {"not_on_layout": "that piece is not on this bench's layout",
                                 "needs_bytes": "an image or file piece's new version is made by uploading the file"}


def _error(status: int, code: Literal["closed", "refused"], detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content=ErrorResponse(code=code, detail=detail).model_dump())


@router.post("/api/benches/{bench_id}/pieces/{piece_id}/versions", response_model=CommandApplied, responses={
    **WRITE_ERRORS, **BENCH_ERRORS,
    409: {"model": CommandRefused, "description": "`refused`, with the reason; the bench is left as it was"},
    410: {"model": ErrorResponse, "description": "`closed`: the bench is closed and takes no change"}})
async def new_version(signed_in: Person, bench_id: int, piece_id: Annotated[int, Path(ge=1)], body: NewVersionRequest,
                      turn_id: TurnId = None) -> CommandApplied | JSONResponse:
    """200 `CommandApplied`: `piece_id` is the new version, `seq` the link that made it one; 401 `unauthorized`; 403
    `forbidden`; 404 `not_found`; 409 `CommandRefused`; 410 `closed`; 422 `refused` for a piece not on the bench's
    layout or of a kind only an upload makes, or a `turn_id` not of the person's own turns on the bench's chat; 503
    `unavailable`."""
    owner = owner_of(signed_in)
    try:
        by = await by_of(owner, bench_id, turn_id)
        if by is None:
            return _error(422, "refused", NOT_YOURS)
        applied = await add_version(owner, bench_id, piece_id, by, Text(body.title, body.body), RULES)
    except BenchNotFound:
        return not_found()
    except BenchClosed:
        return _error(410, "closed", "the bench is closed")
    except (WorkshopUnavailable, ChatsUnavailable):
        return unavailable()
    if isinstance(applied, str):
        return _error(422, "refused", _UNTRIED[applied])
    if applied.outcome != "accepted":
        refused = CommandRefused(code="refused", reason=applied.outcome, seq=applied.seq,
                                 detail="the bench refused that version")
        return JSONResponse(status_code=409, content=refused.model_dump())
    return CommandApplied(seq=applied.seq, piece_id=applied.piece_id)
