"""A file or a link a person puts into a chat (`POST /api/chats/{id}/files`, `.../links`). Each is judged before anything
is written: a file's bytes as an upload to a bench is (`api.bench_files`), a link's address by `workshop.embed`. Then the
chat's bench is made when it has none (`channels.chat_bench.bench_of_chat`), the thing recorded as the person's own turn
in the conversation the chat's thread carries, worded as the piece's title (a file's name), and added as a piece of that
turn, so it is drawn under the turn that brought it. The name, the address and the title stay out of the logs."""

import logging
from collections.abc import Awaitable, Callable

from fastapi import APIRouter, Header, Request
from fastapi.responses import JSONResponse

from .. import logs, services
from ..channels import camera_piece, chat_turns, person_turn
from ..channels.chat_bench import bench_of_chat
from ..chats.chats import ChatError, ChatNotFound, Chats, ChatsUnavailable
from ..conversations.conversations import ConversationClosed, ConversationsUnavailable
from ..files.intake import Refused, take_stream
from ..files.store import StoreUnavailable
from ..people.model import Person
from ..workshop import bench_file, embed
from ..workshop.camera_piece import CameraRef, encode
from ..workshop.commands import Add
from ..workshop.model import By, Owner, Text
from ..workshop.workshop import Applied, BenchClosed, Workshop, WorkshopError
from .bench_files import CODES, says_too_long
from .benches import RULES
from .camera_piece_models import ChatCamera
from .chats import ONE, WRITE, ChatId, not_found, unavailable
from .chats_models import ChatDropped, ChatLink, ChatLinkRefused
from .models import ErrorResponse
from .person import Person as SignedInPerson, Uploading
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
    if missing := await _missing(who, chat_id):
        return missing
    if says_too_long(request, bench_file.CONFIG.max_bytes):
        status, code, detail = CODES["too_large"]
        return JSONResponse(status_code=status, content=ErrorResponse(code=code, detail=detail).model_dump())
    try:
        stored = await take_stream(who.household_id, request.stream(), x_file_name, x_file_type, bench_file.CONFIG)
    except Refused as e:
        status, code, detail = CODES[e.reason]
        return JSONResponse(status_code=status, content=ErrorResponse(code=code, detail=detail).model_dump())
    except StoreUnavailable:
        return unavailable()

    async def add(owner: Owner, bench: int, by: By) -> Applied:
        return await bench_file.add_stored(owner, bench, by, stored, RULES)

    return await _placed(who, chat_id, stored.name, add, "chat.dropped", "the bench refused that file")


@router.post("/api/chats/{chat_id}/links", response_model=ChatDropped, responses={
    **WRITE, 404: ONE[404],
    409: {"model": CommandRefused, "description": "`refused`, with the reason (`full`); logged as the bench's next seq. "
          "The turn is kept."},
    410: {"model": ErrorResponse, "description": "`closed`: the chat's bench is closed"},
    422: {"model": ChatLinkRefused, "description": "`refused`: the address is not one the kind takes (`bad_site`, "
          "`bad_video`); a path or body outside its model gets FastAPI's own validation error, which is not this "
          "schema"}})
async def add_link(signed_in: SignedInPerson, chat_id: ChatId, body: ChatLink) -> ChatDropped | JSONResponse:
    """200 `ChatDropped`; 401 `unauthorized`; 403 `forbidden`; 404 `not_found`; 409 `CommandRefused`; 410 `closed`;
    422 `ChatLinkRefused`; 503 `unavailable`. A refused address leaves no turn and makes no bench."""
    who = signed_in.person
    if missing := await _missing(who, chat_id):
        return missing
    shown = embed.piece_body(body.kind, body.url, body.start)
    if shown is None:
        refused = ChatLinkRefused(code="refused", reason="bad_site" if body.kind == "site" else "bad_video",
                                  detail="that address cannot be shown")
        return JSONResponse(status_code=422, content=refused.model_dump())
    limit = RULES.title_max_chars
    title = " ".join(body.title.split())[:limit].strip() or (embed.https_host(body.url.strip()) or "")[:limit]

    async def add(owner: Owner, bench: int, by: By) -> Applied:
        return await services.get(Workshop).apply(owner, bench, Add(by, body.kind, Text(title, shown)))

    return await _placed(who, chat_id, title, add, "chat.linked", "the bench refused that link")


@router.post("/api/chats/{chat_id}/cameras", response_model=ChatDropped, responses={
    **WRITE, 404: ONE[404],
    409: {"model": CommandRefused, "description": "`refused`, with the reason (`full`); logged as the bench's next seq. "
          "The turn is kept."},
    410: {"model": ErrorResponse, "description": "`closed`: the chat's bench is closed"},
    422: {"description": "a path or body outside its model gets FastAPI's own validation error, which is not this schema"}})
async def add_camera(signed_in: SignedInPerson, chat_id: ChatId, body: ChatCamera) -> ChatDropped | JSONResponse:
    """200 `ChatDropped`; 401 `unauthorized`; 403 `forbidden`; 404 `not_found` (no such chat, or no camera that may be
    put on a project has those ids); 409 `CommandRefused`; 410 `closed`; 503 `unavailable`. A camera refused leaves no
    turn and makes no bench."""
    who = signed_in.person
    if missing := await _missing(who, chat_id):
        return missing
    got = await camera_piece.shown_title(who.household_id, body.camera, body.connection)
    if got is None:
        return unavailable()
    if not got:
        return not_found()
    title = " ".join(got.split())[:RULES.title_max_chars]
    named = encode(CameraRef(body.connection, body.camera))

    async def add(owner: Owner, bench: int, by: By) -> Applied:
        return await services.get(Workshop).apply(owner, bench, Add(by, "camera", Text(title, named)))

    return await _placed(who, chat_id, title, add, "chat.camera", "the bench refused that camera")


async def _missing(who: Person, chat_id: int) -> JSONResponse | None:
    """404 or 503 when the person has no such chat or chats cannot be read, asked before anything is read or written."""
    try:
        await services.get(Chats).get(who.household_id, who.id, chat_id)
    except ChatNotFound:
        return not_found()
    except ChatsUnavailable:
        return unavailable()
    return None


async def _placed(who: Person, chat_id: int, words: str, add: Callable[[Owner, int, By], Awaitable[Applied]],
                  event: str, refusal: str) -> ChatDropped | JSONResponse:
    """What a person puts into a chat, once judged: the chat's bench (made now when it has none), their own turn worded
    `words`, and `add`'s piece on that turn, logged as `event` with ids alone. A bench that a filing closed
    meanwhile gives way, once, to the one the chat is on now; one closed with the chat still on it is `closed`."""
    owner = Owner(who.household_id, who.id)
    try:
        bench = await bench_of_chat(owner, chat_id)
        _, turn = await person_turn.stored(chat_turns.on_chat(who.household_id, who.id, chat_id, bench, words), who)
        by = By(who.id, turn=turn.id)
        try:
            applied = await add(owner, bench, by)
        except BenchClosed:
            now = await bench_of_chat(owner, chat_id)
            if now == bench:
                raise
            bench = now
            applied = await add(owner, bench, by)
    except ChatNotFound:
        return not_found()
    except BenchClosed:
        return JSONResponse(status_code=410, content=ErrorResponse(code="closed", detail="the chat's bench is closed").model_dump())
    except (ChatError, WorkshopError, ConversationsUnavailable, ConversationClosed):
        return unavailable()
    logs.info(log, event, chat=chat_id, bench=bench, turn=turn.id, seq=applied.seq, outcome=applied.outcome)
    if applied.outcome != "accepted":
        refused = CommandRefused(code="refused", reason=applied.outcome, seq=applied.seq, detail=refusal)
        return JSONResponse(status_code=409, content=refused.model_dump())
    return ChatDropped(seq=applied.seq, piece_id=applied.piece_id, bench_id=bench, turn_id=turn.id)
