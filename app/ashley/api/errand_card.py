"""An errand's card (`GET /api/work/errands/{kind}/{id}`): what the person asked, what she understood, each check with what
it did and cited, what waits for their yes and whether it was told. Only the asker reads it; an errand that is
someone else's, unknown, or of a kind that has no card (a standing errand keeps its row) is the same 404. Its person
confirms what she assumed on it there too. Logs `work.errand_card` and `work.errand_confirmed` with the kind, id and
counts, never what a card says."""

import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Path
from fastapi.responses import JSONResponse

from .. import logs, services
from ..channels.board import BoardUnavailable
from ..conversations.conversations import ConversationsUnavailable
from ..errands.errands import ErrandsUnavailable
from ..people.people import PeopleUnavailable
from ..senses.wakes import Wakes, WakesUnavailable
from .errand_card_models import ErrandCard
from .errand_card_read import one_shot, open_errand
from .models import ErrorResponse
from .person import Person

router = APIRouter()
log = logging.getLogger("ashley.api")


@router.get("/api/work/errands/{kind}/{errand_id}", response_model=ErrandCard, responses={
    401: {"model": ErrorResponse, "description": "`unauthorized`: no live session"},
    404: {"model": ErrorResponse, "description": "`not_found`: no errand of yours of that kind has that id"},
    422: {"description": "FastAPI's validation error: an unknown kind, or an id below 1"},
    503: {"model": ErrorResponse, "description": "`unavailable`: a store holding part of it could not be reached"}})
async def errand_card(signed_in: Person, kind: Literal["errand", "open_errand"],
                      errand_id: Annotated[int, Path(ge=1)]) -> ErrandCard | JSONResponse:
    """200 `ErrandCard`: `errand_id` is a one-shot errand's id (`WorkItem.id` of an `errand`) or an open-ended one's first
    check (`WorkItem.errand_id` of an `open_errand`); 401 `unauthorized`; 404 `not_found`; 503 `unavailable`."""
    me = signed_in.person
    try:
        card = await (open_errand(me, errand_id) if kind == "open_errand" else one_shot(me, errand_id))
    except (BoardUnavailable, ConversationsUnavailable, ErrandsUnavailable, PeopleUnavailable, WakesUnavailable):
        return JSONResponse(status_code=503, content=ErrorResponse(
            code="unavailable", detail="that errand is unavailable right now; try again shortly").model_dump())
    if card is None:
        return JSONResponse(status_code=404, content=ErrorResponse(code="not_found", detail="no such errand").model_dump())
    logs.info(log, "work.errand_card", kind=kind, errand=errand_id, checks=len(card.errand_checks), for_you=len(card.for_you))
    return card


@router.post("/api/work/errands/open_errand/{errand_id}/confirm", response_model=ErrandCard, responses={
    401: {"model": ErrorResponse, "description": "`unauthorized`: no live session"},
    404: {"model": ErrorResponse, "description": "`not_found`: no open-ended errand of yours has that id"},
    409: {"model": ErrorResponse, "description": "`nothing_assumed`: she assumed nothing on that errand"},
    422: {"description": "FastAPI's validation error: an id below 1"},
    503: {"model": ErrorResponse, "description": "`unavailable`: a store holding part of it could not be reached"}})
async def confirm_assumed(signed_in: Person, errand_id: Annotated[int, Path(ge=1)]) -> ErrandCard | JSONResponse:
    """The errand's person says what she assumed (`ErrandCard.assumed`) is right: every check of it keeps when, and her
    reading is no longer shown unconfirmed. Again changes nothing. Only the person it is for; anyone else gets the same
    404 as an unknown id. 200 the `ErrandCard` as it now reads; 401 `unauthorized`; 404 `not_found`; 409
    `nothing_assumed`; 503 `unavailable`."""
    me = signed_in.person
    try:
        confirmed = await services.get(Wakes).confirm_assumed(me.household_id, me.id, errand_id)
        card = await open_errand(me, errand_id)
    except (BoardUnavailable, ConversationsUnavailable, PeopleUnavailable, WakesUnavailable):
        return JSONResponse(status_code=503, content=ErrorResponse(
            code="unavailable", detail="that errand is unavailable right now; try again shortly").model_dump())
    if card is None:
        return JSONResponse(status_code=404, content=ErrorResponse(code="not_found", detail="no such errand").model_dump())
    if not confirmed:
        return JSONResponse(status_code=409, content=ErrorResponse(
            code="nothing_assumed", detail="she assumed nothing on that errand").model_dump())
    logs.info(log, "work.errand_confirmed", errand=errand_id, assumed=len(card.assumed))
    return card
