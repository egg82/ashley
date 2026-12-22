"""A person's chats: titled groups of their conversations, each theirs alone. Another person's chat, a deleted one and
one that never existed are the same 404 `not_found`. A chat's conversations read back with their turns as a web thread's
do, a turn said privately to another participant left out. Logs ids and counts, never titles or turns."""

import logging
from dataclasses import replace
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path, Query
from fastapi.responses import JSONResponse, Response

from .. import logs, services
from ..channels import chat_turns, pasted
from ..chats.chats import Bench, Chat, ChatNotFound, Chats, ChatsUnavailable, Cursor
from ..conversations.conversations import Conversations, ConversationsUnavailable
from ..conversations.inflight import InFlightUnavailable
from ..conversations.model import Attachment, Cursor as ConversationCursor
from ..runs.runs import RunsUnavailable
from ..workshop.model import Owner
from ..workshop.workshop import Workshop, WorkshopError
from .benches import RULES
from .chat import answer, conversation_turns
from .chat_models import ChatMessage
from .chats_models import ChatConversations, ChatList, ChatNew, ChatPast, ChatRename, ChatSummary
from .history import cursor_text, heard_by, parse_cursor
from .models import ChatReply, ErrorResponse
from .person import Person

log = logging.getLogger("ashley.api")
router = APIRouter()

PLACEHOLDER = "New chat"
_SIGNED_IN: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "`unauthorized`: no live session"},
    503: {"model": ErrorResponse, "description": "`unavailable`: the database could not be reached"}}
_WRITE: dict[int | str, dict[str, Any]] = {
    **_SIGNED_IN, 403: {"model": ErrorResponse, "description": "`forbidden`: from another site, or not JSON"}}
_ONE: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "`not_found`: no chat of yours has that id"},
    422: {"model": ErrorResponse, "description": "a path or body outside its model gets FastAPI's own validation error, "
          "which is not this schema"}}
_REFUSED: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorResponse, "description": "`refused`: `before` is not one a page returned, or a title is only "
          "whitespace; a path or query outside its model gets FastAPI's own validation error, which is not this schema"}}
_Id = Annotated[int, Path(ge=1)]


def _error(status: int, code: Literal["not_found", "refused", "unavailable"], detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content=ErrorResponse(code=code, detail=detail).model_dump())


def _unavailable() -> JSONResponse:
    return _error(503, "unavailable", "chats are unavailable right now; try again shortly")


def _not_found() -> JSONResponse:
    return _error(404, "not_found", "no such chat")


def _summary(chat: Chat) -> ChatSummary:
    return ChatSummary(id=chat.id, title=chat.title, bench_id=chat.bench_id, created_at=chat.created_at,
                       last_active_at=chat.last_active_at)


def _title(text: str | None) -> str | None:
    """The text trimmed and cut to the workshop's title length, None when nothing is left."""
    cut = (text or "").strip()[:RULES.title_max_chars].strip()
    return cut or None


def _after(before: str | None) -> Cursor | None:
    found = None if before is None else parse_cursor(before)
    return None if found is None else Cursor(found.last_activity_at, found.id)


def _text(cursor: Cursor | None) -> str | None:
    return None if cursor is None else cursor_text(ConversationCursor(cursor.last_active_at, cursor.id))


@router.get("/api/chats", response_model=ChatList, responses={**_SIGNED_IN, **_REFUSED})
async def chats(signed_in: Person, limit: Annotated[int, Query(ge=1, le=50)] = 20,
                before: Annotated[str | None, Query(max_length=64)] = None,
                project: Annotated[str | None, Query(pattern=r"^(loose|[0-9]{1,18})$")] = None) -> ChatList | JSONResponse:
    """200 `ChatList`, the person's chats newest activity first, `limit` at a time from `before` (a `next` a page
    returned); `project` is a bench id for the chats on that bench or `loose` for those on none; 401 `unauthorized`;
    422 `refused` for a `before` no page returned; 503 `unavailable`."""
    who = signed_in.person
    after = _after(before)
    if before is not None and after is None:
        return _error(422, "refused", "that is not a place in the chats")
    bench: Bench = None if project is None else project if project == "loose" else int(project)
    try:
        page = await services.get(Chats).of_owner(who.household_id, who.id, limit, after, bench)
    except ChatsUnavailable:
        return _unavailable()
    return ChatList(chats=[_summary(c) for c in page.items], next=_text(page.next))


@router.post("/api/chats", response_model=ChatSummary, status_code=201, responses={**_WRITE, 422: _ONE[422]})
async def create_chat(signed_in: Person, body: ChatNew) -> ChatSummary | JSONResponse:
    """201 `ChatSummary`, a new loose chat with no conversation yet, titled `title` or "New chat"; 401 `unauthorized`;
    403 `forbidden`; 503 `unavailable`."""
    who = signed_in.person
    try:
        made = await services.get(Chats).create(who.household_id, who.id, _title(body.title) or PLACEHOLDER)
    except ChatsUnavailable:
        return _unavailable()
    return _summary(made)


@router.get("/api/chats/{chat_id}", response_model=ChatSummary, responses={**_SIGNED_IN, **_ONE})
async def get_chat(signed_in: Person, chat_id: _Id) -> ChatSummary | JSONResponse:
    """200 `ChatSummary`; 401 `unauthorized`; 404 `not_found`; 503 `unavailable`."""
    who = signed_in.person
    try:
        return _summary(await services.get(Chats).get(who.household_id, who.id, chat_id))
    except ChatNotFound:
        return _not_found()
    except ChatsUnavailable:
        return _unavailable()


@router.patch("/api/chats/{chat_id}", response_model=ChatSummary, responses={**_WRITE, **_ONE})
async def rename_chat(signed_in: Person, chat_id: _Id, body: ChatRename) -> ChatSummary | JSONResponse:
    """200 `ChatSummary` with the new `title`, trimmed and cut to the workshop's title length; 401 `unauthorized`; 403
    `forbidden`; 404 `not_found`; 422 `refused` for a title of only whitespace; 503 `unavailable`."""
    who = signed_in.person
    title = _title(body.title)
    if title is None:
        return _error(422, "refused", "a chat's title is not only whitespace")
    try:
        return _summary(await services.get(Chats).rename(who.household_id, who.id, chat_id, title))
    except ChatNotFound:
        return _not_found()
    except ChatsUnavailable:
        return _unavailable()


@router.delete("/api/chats/{chat_id}", status_code=204, responses={**_WRITE, **_ONE})
async def delete_chat(signed_in: Person, chat_id: _Id) -> Response:
    """204 once the chat is gone from the list and from every read; its conversations are kept. 401 `unauthorized`; 403
    `forbidden`; 404 `not_found`, as for one already deleted; 503 `unavailable`."""
    who = signed_in.person
    try:
        await services.get(Chats).delete(who.household_id, who.id, chat_id)
    except ChatNotFound:
        return _not_found()
    except ChatsUnavailable:
        return _unavailable()
    return Response(status_code=204)


@router.get("/api/chats/{chat_id}/conversations", response_model=ChatConversations, responses={
    **_SIGNED_IN, **_ONE, **_REFUSED})
async def chat_conversations(signed_in: Person, chat_id: _Id, limit: Annotated[int, Query(ge=1, le=20)] = 5,
                             before: Annotated[str | None, Query(max_length=64)] = None
                             ) -> ChatConversations | JSONResponse:
    """200 `ChatConversations`: the chat's conversations with a turn, newest activity first, `limit` at a time from
    `before` (a `next` a page returned), each with its turns oldest first as `GET /api/chat/conversation` shows them,
    `piece_ids` on her answers on the chat's bench; 401 `unauthorized`; 404 `not_found`; 422 `refused` for a `before`
    no page returned; 503 `unavailable`."""
    who = signed_in.person
    after = _after(before)
    if before is not None and after is None:
        return _error(422, "refused", "that is not a place in the chat")
    try:
        chat = await services.get(Chats).get(who.household_id, who.id, chat_id)
        members = await services.get(Chats).conversations(who.household_id, who.id, chat_id, limit, after)
        past = [await _past(who.household_id, who.id, chat, i) for i in members.ids]
    except ChatNotFound:
        return _not_found()
    except (ChatsUnavailable, ConversationsUnavailable, RunsUnavailable, InFlightUnavailable, WorkshopError):
        return _unavailable()
    logs.info(log, "chat.read", chat=chat_id, person=who.id, count=len(past))
    return ChatConversations(talks=[p for p in past if p is not None], next=_text(members.next))


@router.post("/api/chats/{chat_id}/messages", response_model=ChatReply, responses={
    **_WRITE, **_ONE, 422: {"model": ErrorResponse, "description": "`refused` when she declined; a path or body outside "
                            "its model gets FastAPI's own validation error, which is not this schema"}})
async def send_in_chat(signed_in: Person, chat_id: _Id, body: ChatMessage) -> ChatReply | JSONResponse:
    """Her turn on the chat's thread, `chat:<id>`, as `POST /api/chat/messages` takes one on the stream: the
    conversation the thread carries, a new one of the same chat when the last closed, working the chat's bench. 200
    `ChatReply`; 401 `unauthorized`; 403 `forbidden`; 404 `not_found`; 422 `refused`; 503 `unavailable`."""
    who = signed_in.person
    try:
        chat = await services.get(Chats).get(who.household_id, who.id, chat_id)
    except ChatNotFound:
        return _not_found()
    except ChatsUnavailable:
        return _unavailable()
    attached = None if body.attachment is None else Attachment(body.attachment.title, body.attachment.text)
    inbound = chat_turns.on_chat(who.household_id, who.id, chat.id, chat.bench_id, body.text)
    return await answer(replace(inbound, said_aloud=body.said_aloud, attachment=attached,
                                taint=pasted.taint_of(attached)))


async def _past(household_id: int, person_id: int, chat: Chat, conversation_id: int) -> ChatPast | None:
    found = await services.get(Conversations).get(conversation_id)
    if found is None:
        return None
    heard = replace(found, turns=tuple(t for t in found.turns if heard_by(t, person_id)))

    async def touched(turns: frozenset[int]) -> dict[int, tuple[int, ...]]:
        if chat.bench_id is None:
            return {}
        return await services.get(Workshop).turn_pieces(Owner(household_id, person_id), chat.bench_id, turns)

    turns = await conversation_turns(household_id, heard, None, touched)
    return ChatPast(id=found.id, state=found.state, started_at=found.started_at,
                    last_activity_at=found.last_activity_at, turns=turns)
