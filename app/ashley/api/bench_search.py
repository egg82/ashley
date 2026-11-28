"""Searching a signed-in person's own benches and their pieces (`ashley.workshop.workshop.Workshop.search`). Listed
before `api.benches` so `/api/benches/search` is not read as a bench id."""

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from .. import logs, services
from ..workshop.workshop import Workshop, WorkshopUnavailable
from .bench_search_models import BenchMatch, BenchMatches
from .benches import owner_of, unavailable
from .models import ErrorResponse
from .person import Person

log = logging.getLogger("ashley.api.bench_search")
router = APIRouter()
_SEARCH: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "`unauthorized`: no live session"},
    503: {"model": ErrorResponse, "description": "`unavailable`: the workshop could not be reached"},
    422: {"model": ErrorResponse, "description": "a missing or empty `q`, or a `limit` outside 1 to 50, gets "
                                                 "FastAPI's own validation error, which is not this schema"}}


@router.get("/api/benches/search", response_model=BenchMatches, responses=_SEARCH)
async def search_benches(signed_in: Person, q: Annotated[str, Query(min_length=1, max_length=200)],
                 limit: Annotated[int, Query(ge=1, le=50)] = 20) -> BenchMatches | JSONResponse:
    """200 `BenchMatches`: the person's own benches, by title, and pieces, by title and text, matching `q`, best match
    first, at most `limit`; open and closed benches alike. Never another person's. 401 `unauthorized`; 422 for a bad
    `q` or `limit`; 503 `unavailable`. Logs ids and counts, never the query."""
    try:
        found = await services.get(Workshop).search(owner_of(signed_in), q, limit)
    except WorkshopUnavailable:
        return unavailable()
    logs.info(log, "bench.search", person=signed_in.person.id, count=len(found))
    return BenchMatches(benches_found=[BenchMatch(bench_id=m.bench_id, bench_title=m.bench_title, piece_id=m.piece_id,
                                            kind=m.kind, title=m.title, at=m.at, snippet=m.snippet) for m in found])
