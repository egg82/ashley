"""A signed-in person's saved pieces across their own benches (`ashley.workshop.workshop.Workshop.saved`)."""

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from .. import logs, services
from ..chats.chats import ChatsUnavailable
from ..workshop.workshop import Workshop, WorkshopUnavailable
from .bench_saved_chats import with_chats
from .bench_saved_models import SavedList
from .benches import owner_of, unavailable
from .models import ErrorResponse
from .person import Person

log = logging.getLogger("ashley.api.bench_saved")
router = APIRouter()
_SAVED: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "`unauthorized`: no live session"},
    503: {"model": ErrorResponse, "description": "`unavailable`: the workshop or chats could not be reached"},
    422: {"model": ErrorResponse, "description": "a `limit` outside 1 to 100, or a `bench_id` or `before` below 1, gets "
                                                 "FastAPI's own validation error, which is not this schema"}}


@router.get("/api/saved", response_model=SavedList, responses=_SAVED)
async def saved(signed_in: Person, bench_id: Annotated[int | None, Query(ge=1)] = None,
                before: Annotated[int | None, Query(ge=1)] = None,
                limit: Annotated[int, Query(ge=1, le=100)] = 50) -> SavedList | JSONResponse:
    """200 `SavedList`: the person's own saved pieces on a layout or shelf, across all their benches, open and closed,
    but not on a bench a chat was filed from, whose saves the project lists (only bench `bench_id`'s when it is given,
    none when that bench is not theirs), the newest save first, at most `limit`, those saved before save `before` when
    it is given. Never another person's. 401 `unauthorized`; 422 for a bad parameter; 503 `unavailable`."""
    owner = owner_of(signed_in)
    try:
        found = await services.get(Workshop).saved(owner, bench_id, before, limit + 1)
        shown = found[:limit]
        listed = await with_chats(owner, shown)
    except (WorkshopUnavailable, ChatsUnavailable):
        return unavailable()
    logs.info(log, "bench.saved_listed", person=signed_in.person.id, bench=bench_id, count=len(shown))
    return SavedList(saved=listed, next_before=shown[-1].id if len(found) > limit else None)
