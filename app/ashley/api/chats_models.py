"""Wire models for a person's chats (`api.chats`)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..text import NoNul
from ..workshop.commands import Reason
from .models import ChatConversationTurn


class ChatLastLine(BaseModel):
    """The newest turn a chat's page shows: its `text`, cut to 200 characters, as written (hers is Markdown). `said_by`
    is `ashley` for a turn of hers, `person` for one the signed-in person said, `other` for anyone else's."""

    said_by: Literal["person", "ashley", "other"]
    text: str


class ChatSummary(BaseModel):
    """One chat of the signed-in person. `bench_id` is the bench the chat works on, a project's or a loose chat's own
    unlisted one, null while it has none. `last_active_at` is when its latest conversation last had a turn, or
    `created_at` while it has none. `last_line` is null while the chat's page shows no turn, or when its turns could not
    be read. `results` counts the distinct pieces the page draws under its turns (their `piece_ids` in
    `GET /api/chats/{id}/conversations`, those the bench still holds), null when it could not be counted."""

    id: int
    title: str
    bench_id: int | None
    created_at: datetime
    last_active_at: datetime
    last_line: ChatLastLine | None
    results: int | None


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
    """A file or a link put into a chat and added to the chat's bench (made now, unlisted, when the chat had none) as the
    command `seq` adding piece `piece_id` to bench `bench_id`, and drawn under the person's turn `turn_id` that brought
    it, recorded in the chat's conversation and worded as the piece's title (a file's name)."""

    seq: int
    piece_id: int | None
    bench_id: int
    turn_id: int


class ChatLink(BaseModel):
    """A website or a video to put into a chat. `url` is one https address: for a `site` any page but a YouTube or Vimeo
    one, for a `video` a YouTube or Vimeo page or a media file (`workshop.embed`). `start`, a video only, is where it
    starts in seconds; absent, the address's own start if it names one. `title` absent or only whitespace becomes the
    address's host; one over the workshop's title length is cut to it."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["site", "video"]
    url: NoNul
    title: NoNul = ""
    start: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _a_site_has_no_start(self) -> "ChatLink":
        if self.kind == "site" and self.start is not None:
            raise ValueError("only a video has a start")
        return self


class ChatLinkRefused(BaseModel):
    """The address is not one the kind takes, so nothing was kept: no turn, no bench, no piece."""

    code: Literal["refused"]
    reason: Literal["bad_site", "bad_video"]
    detail: str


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
