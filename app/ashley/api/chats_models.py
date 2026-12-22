"""Wire models for a person's chats (`api.chats`)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from ..workshop.commands import Reason
from .models import ChatConversationTurn


class ChatSummary(BaseModel):
    """One chat of the signed-in person. `bench_id` is the bench the chat works on, null for a loose chat.
    `last_active_at` is when its latest conversation last had a turn, or `created_at` while it has none."""

    id: int
    title: str
    bench_id: int | None
    created_at: datetime
    last_active_at: datetime


class ChatList(BaseModel):
    """A page of `ChatSummary`, newest activity first. `next` is the `before` that reads the following page, null on the
    last."""

    chats: list[ChatSummary]
    next: str | None


class ChatNew(BaseModel):
    """A chat to start. A `title` that is absent or only whitespace becomes "New chat"; one over the workshop's title
    length is cut to it. `project`, one of the person's open projects (a bench listed by `GET /api/benches`), is the
    bench the chat works on from the start; absent, the chat is loose."""

    title: str | None = None
    project: int | None = Field(default=None, ge=1)


class ChatFile(BaseModel):
    """The open project (a bench listed by `GET /api/benches`) to file a loose chat into."""

    project: int = Field(ge=1)


class ChatDropped(BaseModel):
    """A file dropped into a chat, kept and added to the chat's bench (made now, unlisted, when the chat had none) as the
    command `seq` adding piece `piece_id` to bench `bench_id`, and drawn under the person's turn `turn_id` that brought
    it, recorded in the chat's conversation and worded as the file's name."""

    seq: int
    piece_id: int | None
    bench_id: int
    turn_id: int


class ChatProject(BaseModel):
    """The title of the project a loose chat becomes: not only whitespace, and cut to the workshop's title length."""

    title: str


class ChatFileRefused(BaseModel):
    """Nothing changed on the chat or either bench. `code` is `in_project` for a chat already in a project, with no
    `reason`; or `refused` when the project refused a command the filing replays onto it, `reason` saying why (`full`:
    it has no room for the chat's pieces)."""

    code: Literal["refused", "in_project"]
    reason: Reason | None
    detail: str


class ChatRename(BaseModel):
    """The new `title` of a chat: not only whitespace, and cut to the workshop's title length."""

    title: str


class ChatPast(BaseModel):
    """One conversation of a chat with its turns, oldest first, as `ChatConversation` shows a web thread's. `state` is as
    of the read."""

    id: int
    state: Literal["open", "idle", "closed"]
    started_at: datetime
    last_activity_at: datetime
    turns: list[ChatConversationTurn]


class ChatConversations(BaseModel):
    """A page of a chat's conversations, newest activity first. `next` is the `before` that reads the following page,
    null on the last."""

    talks: list[ChatPast]
    next: str | None
