"""A bench's talk: a conversation whose thread is the bench's, `bench:<id>`, carried by the shared turn loop as web chat
is (`api.chat`): the owner is the speaker and its only audience, a `brainstorm` conversation, in text, and a held answer
is stored as her turn and announced on `GET /api/live` as a `LiveTurn` for the bench's thread. Only the bench's owner
talks on it or reads it back; anyone else's bench id is 404 `not_found`."""

import logging
from dataclasses import replace
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse

from .. import logs, services
from ..channels.model import Inbound, on_bench
from ..workshop.model import Bench, Piece
from ..workshop.workshop import BenchNotFound, BenchView, Workshop, WorkshopUnavailable
from .benches import not_found, owner_of, unavailable
from .chat import answer, conversation_on
from .chat_pieces import Pieces
from .history import history_page
from .history_models import PastHistory
from .chat_models import BenchMessage, ChatRequest
from .models import ChatConversation, ChatReply, ErrorResponse
from .person import Person

router = APIRouter()
log = logging.getLogger("ashley.api")
_READ: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "`unauthorized`: no live session"},
    404: {"model": ErrorResponse, "description": "`not_found`: no bench of this person's has that id"},
    503: {"model": ErrorResponse, "description": "`unavailable`: a system her reply needs could not be reached"},
    422: {"model": ErrorResponse, "description": "`refused`; a path or body outside its model gets FastAPI's own "
          "validation error instead, which is not this schema"}}


def inbound_for(signed_in: Person, bench_id: int, body: ChatRequest, pasted: Piece | None = None,
                pointed: Piece | None = None) -> Inbound:
    """The message as the turn loop takes it: on the bench's thread, the owner the speaker and its only audience. A
    `pasted` piece, the one the person just put on the bench, and the `pointed` one are told to her with the message,
    in its `note`, which is never stored."""
    who = signed_in.person
    got = on_bench(who.household_id, who.id, bench_id, body.text)
    notes: list[str] = []
    if pasted is not None:
        notes.append(f'[They just put this on the bench with this message: piece {pasted.id}, "{pasted.text.title}", '
                     f'kind {pasted.kind}; read it with bench_read_piece or look at it.]')
    if pointed is not None:
        notes.append(pointing_note(pointed, None))
    return replace(got, note=" ".join(notes)) if notes else got


def pointing_note(pointed: Piece, part: str | None) -> str:
    """What she is told of the piece, and of the part of it, a person is pointing at as they send a message."""
    if part is None:
        return f'[They are pointing at piece {pointed.id}, "{pointed.text.title}", as they send this: "this one" means it.]'
    return (f'[They are pointing at the part named "{part}" of piece {pointed.id}, "{pointed.text.title}", as they send '
            f'this: "this one" means that part.]')


async def _owned(signed_in: Person, bench_id: int) -> Bench | JSONResponse:
    found = await _read(signed_in, bench_id)
    return found if isinstance(found, JSONResponse) else found.bench


async def _read(signed_in: Person, bench_id: int) -> BenchView | JSONResponse:
    try:
        return await services.get(Workshop).read(owner_of(signed_in), bench_id)
    except BenchNotFound:
        return not_found()
    except WorkshopUnavailable:
        return unavailable()


@router.post("/api/benches/{bench_id}/messages", response_model=ChatReply, responses={
    **_READ, 403: {"model": ErrorResponse, "description": "`forbidden`: from another site, or not JSON"},
    410: {"model": ErrorResponse, "description": "`closed`: the bench is closed"}})
async def send_on_bench(signed_in: Person, bench_id: int, body: BenchMessage) -> ChatReply | JSONResponse:
    """200 `ChatReply`; 401 `unauthorized`; 403 `forbidden`; 404 `not_found`; 410 `closed`; 422 `refused` when she
    declined or `piece_id` is not a piece on the bench (a `pointing` that is not one is dropped); 503 `unavailable`."""
    view = await _read(signed_in, bench_id)
    if isinstance(view, JSONResponse):
        return view
    if view.bench.closed_at is not None:
        return JSONResponse(status_code=410, content=ErrorResponse(code="closed", detail="the bench is closed").model_dump())
    on_this_bench = {p.id: p for p in view.pieces}
    if body.piece_id is not None and body.piece_id not in on_this_bench:
        return JSONResponse(status_code=422, content=ErrorResponse(
            code="refused", detail="that piece is not on this bench").model_dump())
    pasted = on_this_bench[body.piece_id] if body.piece_id is not None else None
    pointed = on_this_bench.get(body.pointing) if body.pointing is not None else None
    if body.pointing is not None and pointed is None:
        logs.info(log, "pointing_dropped", bench=bench_id, piece=body.pointing)
    return await answer(inbound_for(signed_in, bench_id, body, pasted, pointed))


@router.get("/api/benches/{bench_id}/conversation", response_model=ChatConversation, responses=_READ)
async def bench_conversation(signed_in: Person, bench_id: int, request: Request) -> ChatConversation | JSONResponse:
    """200 `ChatConversation` of the bench's thread; 401 `unauthorized`; 404 `not_found`; 503 `unavailable`."""
    bench = await _owned(signed_in, bench_id)
    if isinstance(bench, JSONResponse):
        return bench
    owner = owner_of(signed_in)

    async def touched(turns: frozenset[int]) -> tuple[Pieces, Pieces]:
        shop = services.get(Workshop)
        return await shop.turn_pieces(owner, bench.id, turns), await shop.own_turn_pieces(owner, bench.id, turns)

    return await conversation_on(signed_in.person.household_id, bench.thread, request, touched=touched)


@router.get("/api/benches/{bench_id}/conversations", response_model=PastHistory, responses={
    **_READ, 422: {"model": ErrorResponse, "description": "`refused`: `before` is not one a page returned"}})
async def bench_history(signed_in: Person, bench_id: int, limit: Annotated[int, Query(ge=1, le=50)] = 10,
                        before: Annotated[str | None, Query(max_length=64)] = None) -> PastHistory | JSONResponse:
    """200 `PastHistory` of every conversation on the bench's thread, closed ones too, paged as `GET
    /api/chat/conversations` is and read one by one from `GET /api/chat/conversations/{id}`; 401 `unauthorized`; 404
    `not_found`; 422 `refused`; 503 `unavailable`."""
    bench = await _owned(signed_in, bench_id)
    if isinstance(bench, JSONResponse):
        return bench
    return await history_page(signed_in.person, limit, before, bench.thread)
