"""Wire models for a person's chats (`api.chats`)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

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
    length is cut to it."""

    title: str | None = None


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
