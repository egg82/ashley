"""A loose chat joins a project: filed into an open one (`Workshop.file`, all or nothing), or its own bench made one
(`Workshop.list_bench`). Another person's chat or project, a deleted chat and a closed project are the same 404
`not_found`. Logs ids and outcomes, never titles."""

import logging
from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from .. import logs, services
from ..chats.chats import Chat, ChatNotFound, Chats, ChatsUnavailable
from ..workshop.commands import Reason
from ..workshop.model import Owner
from ..workshop.workshop import BenchClosed, BenchNotFound, Workshop, WorkshopError
from .chats import ONE, WRITE, ChatId, error, is_project, not_found, title_of, unavailable
from .chat_rows import summary
from .chats_models import ChatFile, ChatFileRefused, ChatProject, ChatSummary
from .person import Person

log = logging.getLogger("ashley.api")
router = APIRouter()

_IN_PROJECT: dict[int | str, dict[str, Any]] = {
    409: {"model": ChatFileRefused, "description": "`in_project` or `refused`: nothing changed"}}


def _refused(reason: Reason | None) -> JSONResponse:
    found = ChatFileRefused(code="in_project" if reason is None else "refused", reason=reason,
                            detail="the chat is already in a project" if reason is None else "the project refused it")
    return JSONResponse(status_code=409, content=found.model_dump())


async def _loose(owner: Owner, chat: Chat) -> bool:
    """Whether the chat is in no project: it has no bench, or its own unlisted one."""
    return chat.bench_id is None or not (await services.get(Workshop).read(owner, chat.bench_id)).bench.listed


@router.post("/api/chats/{chat_id}/file", response_model=ChatSummary, responses={**WRITE, **ONE, **_IN_PROJECT})
async def file_chat(signed_in: Person, chat_id: ChatId, body: ChatFile) -> ChatSummary | JSONResponse:
    """File a loose chat into open project `project`, all or nothing: the pieces on its own bench are added to the
    project's, each under the message that made it, with their links and saves, and its own bench is closed as it is;
    from then on the chat works on the project's bench. 200 `ChatSummary`; 401 `unauthorized`; 403 `forbidden`; 404
    `not_found` for the chat or the project; 409 `ChatFileRefused`; 503 `unavailable`."""
    who = signed_in.person
    owner = Owner(who.household_id, who.id)
    try:
        chat = await services.get(Chats).get(who.household_id, who.id, chat_id)
        if not await is_project(owner, body.project):
            return error(404, "not_found", "no such project")
        if not await _loose(owner, chat):
            return _refused(None)
        if chat.bench_id is None:
            if await services.get(Chats).set_bench(who.household_id, who.id, chat_id, body.project) != body.project:
                return _refused(None)
        else:
            filed = await services.get(Workshop).file(owner, chat.bench_id, body.project)
            if filed.outcome != "filed":
                return _refused(None if filed.outcome == "in_project" else filed.outcome)
        logs.info(log, "chat.filed", chat=chat_id, bench=body.project)
        return await summary(await services.get(Chats).get(who.household_id, who.id, chat_id))
    except ChatNotFound:
        return not_found()
    except (BenchNotFound, BenchClosed):
        return error(404, "not_found", "no such project")
    except (ChatsUnavailable, WorkshopError):
        return unavailable()


@router.post("/api/chats/{chat_id}/project", response_model=ChatSummary, responses={
    **WRITE, **ONE, **_IN_PROJECT})
async def make_project(signed_in: Person, chat_id: ChatId, body: ChatProject) -> ChatSummary | JSONResponse:
    """Make a loose chat a project titled `title` (trimmed and cut to the workshop's title length): its own bench, with
    nothing copied, or a new one when it has none, is listed among the person's benches. 200 `ChatSummary`; 401
    `unauthorized`; 403 `forbidden`; 404 `not_found`; 409 `ChatFileRefused` `in_project`; 422 `refused` for a title of
    only whitespace; 503 `unavailable`."""
    who = signed_in.person
    owner = Owner(who.household_id, who.id)
    title = title_of(body.title)
    if title is None:
        return error(422, "refused", "a project's title is not only whitespace")
    try:
        chat = await services.get(Chats).get(who.household_id, who.id, chat_id)
        if not await _loose(owner, chat):
            return _refused(None)
        if chat.bench_id is None:
            made = await services.get(Workshop).open(owner, title)
            if await services.get(Chats).set_bench(who.household_id, who.id, chat_id, made.id) != made.id:
                return _refused(None)
        elif await services.get(Workshop).list_bench(owner, chat.bench_id, title) is None:
            return _refused(None)
        logs.info(log, "chat.project", chat=chat_id)
        return await summary(await services.get(Chats).get(who.household_id, who.id, chat_id))
    except ChatNotFound:
        return not_found()
    except (ChatsUnavailable, WorkshopError):
        return unavailable()
