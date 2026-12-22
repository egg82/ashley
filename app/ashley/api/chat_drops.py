"""A file dropped into a chat (`POST /api/chats/{id}/files`): the bytes judged and kept as an upload to a bench is
(`api.bench_files`), the chat's bench made when it has none (`channels.chat_bench.bench_of_chat`), the drop recorded as
the person's own turn in the conversation the chat's thread carries, worded as the file's name, and the file added as a
piece of that turn, so it is drawn under the turn that brought it. The name stays out of the logs."""

import logging

from fastapi import APIRouter, Header, Request
from fastapi.responses import JSONResponse

from .. import logs, services
from ..channels import chat_turns, person_turn
from ..channels.chat_bench import bench_of_chat
from ..chats.chats import ChatError, ChatNotFound, Chats, ChatsUnavailable
from ..conversations.conversations import ConversationClosed, ConversationsUnavailable
from ..files.intake import Refused, take
from ..files.store import StoreUnavailable
from ..workshop import bench_file
from ..workshop.model import By, Owner
from ..workshop.workshop import BenchClosed, WorkshopError
from .bench_files import CODES, read_body
from .benches import RULES
from .chats import ONE, WRITE, ChatId, not_found, unavailable
from .chats_models import ChatDropped
from .models import ErrorResponse
from .person import Uploading
from .workshop_models import CommandRefused

log = logging.getLogger("ashley.api")
router = APIRouter()


@router.post("/api/chats/{chat_id}/files", response_model=ChatDropped, openapi_extra={"requestBody": {
    "required": True, "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}}}},
             responses={**WRITE, **ONE,
                        409: {"model": CommandRefused, "description": "`refused`, with the reason (`full`); logged "
                              "as the bench's next seq. The bytes stay stored and the turn is kept."},
                        410: {"model": ErrorResponse, "description": "`closed`: the chat's bench is closed"},
                        413: {"model": ErrorResponse, "description": "`too_large`: over `files.json`'s `max_bytes`"},
                        415: {"model": ErrorResponse, "description": "`unsupported`: the bytes are no type a bench "
                              "takes, or not the type `X-File-Type` says"}})
async def drop_file(signed_in: Uploading, chat_id: ChatId, request: Request,
                    x_file_name: str = Header(default="file"), x_file_type: str = Header(default="")
                    ) -> ChatDropped | JSONResponse:
    """200 `ChatDropped`; 401 `unauthorized`; 403 `forbidden`; 404 `not_found`; 409 `CommandRefused`; 410 `closed`;
    413 `too_large`; 415 `unsupported`; 422 `refused` for an empty file; 503 `unavailable`. A file the bytes refuse
    leaves no turn and makes no bench."""
    who = signed_in.person
    owner = Owner(who.household_id, who.id)
    try:
        await services.get(Chats).get(who.household_id, who.id, chat_id)
    except ChatNotFound:
        return not_found()
    except ChatsUnavailable:
        return unavailable()
    data = await read_body(request, bench_file.CONFIG.max_bytes)
    if data is None:
        status, code, detail = CODES["too_large"]
        return JSONResponse(status_code=status, content=ErrorResponse(code=code, detail=detail).model_dump())
    try:
        stored = await take(who.household_id, data, x_file_name, x_file_type, bench_file.CONFIG)
        bench = await bench_of_chat(owner, chat_id)
        _, turn = await person_turn.stored(chat_turns.on_chat(who.household_id, who.id, chat_id, bench, stored.name), who)
        applied = await bench_file.add_stored(owner, bench, By(who.id, turn=turn.id), stored, RULES)
    except Refused as e:
        status, code, detail = CODES[e.reason]
        return JSONResponse(status_code=status, content=ErrorResponse(code=code, detail=detail).model_dump())
    except ChatNotFound:
        return not_found()
    except BenchClosed:
        return JSONResponse(status_code=410, content=ErrorResponse(code="closed", detail="the chat's bench is closed").model_dump())
    except (ChatError, WorkshopError, StoreUnavailable, ConversationsUnavailable, ConversationClosed):
        return unavailable()
    logs.info(log, "chat.dropped", chat=chat_id, bench=bench, turn=turn.id, seq=applied.seq, outcome=applied.outcome)
    if applied.outcome != "accepted":
        refused = CommandRefused(code="refused", reason=applied.outcome, seq=applied.seq,
                                 detail="the bench refused that file")
        return JSONResponse(status_code=409, content=refused.model_dump())
    return ChatDropped(seq=applied.seq, piece_id=applied.piece_id, bench_id=bench, turn_id=turn.id)
