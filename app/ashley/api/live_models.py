"""Wire models for the open screens' feed (`api.live`, and the kiosk's, `api.kiosk`): one `LiveEvent` per `data:` line."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, RootModel

from ..live.events import PageRoom


class LiveState(BaseModel):
    """Her state in one turn on a channel this person may see: their own (a DM, their web chat) or a shared one (a
    satellite, a shared Discord channel), never which room or who is talking. `turn` is a random token naming the
    turn. A screen shows her `listening`, `thinking` or `speaking` while any turn it heard is, until that turn's `idle` or
    `at_most_s` after it heard the state, whichever is first."""

    type: Literal["state"]
    turn: str
    state: Literal["listening", "thinking", "speaking", "idle"]
    at_most_s: float


class LiveTurn(BaseModel):
    """A turn was stored on `thread`, one of this person's own threads (`ChatConversation.thread` names the web one):
    a page showing it reads the conversation back."""

    type: Literal["turn"]
    thread: str


class LiveFailed(BaseModel):
    """A turn on `thread`, one of this person's own, ended with no reply after its request had returned pending (an
    empty `ChatReply.body` with `follows`): a page showing it shows the person's last message as unanswered, `why`
    as the request would have said (`unavailable` a 503, `refused` a 422); `retrying` it failed and its work is kept to try
    again, `unfinished` it failed with nothing she could say, `too_big` the work was too big for one reply and is not
    tried again: the page words each and no turn of hers carries them."""

    type: Literal["failed"]
    thread: str
    why: Literal["unavailable", "refused", "retrying", "unfinished", "too_big"]


class LiveBench(BaseModel):
    """Command `seq` changed bench `bench_id`, one of this person's own: a page showing it reads the bench back. `by` is
    who made the command (null when no one did): a page not showing the bench says she is working there when it is
    `her`."""

    type: Literal["bench"]
    bench_id: int
    seq: int
    by: Literal["her", "person"] | None


class LiveCue(BaseModel):
    """She cued the player of video piece `piece_id` on this person's bench `bench_id`: `play`, `pause`, or `seek` to
    `seconds`. Heard only by the screens open now; a page showing the piece drives its player and reads nothing back."""

    type: Literal["cue"]
    bench_id: int
    piece_id: int
    action: Literal["play", "pause", "seek"]
    seconds: float | None


class LiveStage(BaseModel):
    """She put piece `piece_id` on the stage of this person's bench view of chat `chat_id`, or gave the stage back to the
    newest result (`piece_id` null). Heard only by the screens open now; a view of another chat does nothing."""

    type: Literal["stage"]
    chat_id: int
    piece_id: int | None


class LivePage(BaseModel):
    """She moved this person's page to `room`, and to bench `bench_id` in the workshop when it is set: each of their
    open pages flies there, or, while the person is in the middle of something, offers to follow her."""

    type: Literal["page"]
    room: PageRoom
    bench_id: int | None


class LiveScreen(BaseModel):
    """Command `seq` changed the screen of device `device_id`, one of the household's: a tablet showing that screen reads
    its layout back, and the Devices room its buttons."""

    type: Literal["screen"]
    device_id: int
    seq: int


class LiveAnnounce(BaseModel):
    """She announced something to this screen (on a person's, they are away; on the hallway tablet, someone is home):
    a page in the foreground plays her voice from `GET /api/voice/clips/{clip}` and shows the line
    `GET /api/voice/clips/{clip}/line` gives. `clip` is the clip's token, its only credential, fetchable for a short
    while; nothing is kept for a screen that did not hear it."""

    type: Literal["announce"]
    clip: str


class LiveFeed(BaseModel):
    """A camera's live feed was put on screens or taken off them: a screen reads back what it shows
    (`GET /api/screens/feed`, the kiosk's `GET /api/kiosk/feed`)."""

    type: Literal["feed"]


class LiveResync(BaseModel):
    """Something may have been missed (the feed reconnected, or this stream fell behind): read back what is shown, and
    forget the turns heard so far."""

    type: Literal["resync"]


class LiveEvent(RootModel[Annotated[LiveState | LiveTurn | LiveFailed | LiveBench | LiveCue | LiveStage | LivePage | LiveScreen | LiveAnnounce | LiveFeed | LiveResync, Field(discriminator="type")]]):
    """One event on `GET /api/live`, the JSON of one `data:` line, told apart by `type`."""


class ScreenVisibility(BaseModel):
    """What a page reports about itself: `screen` is the token it made at load and opened its feed under, `visible`
    whether it is in the foreground now (the Page Visibility API's `visible`), `bench_chat` the chat whose bench view it
    shows, null when it shows none. Sent on every change and on a heartbeat."""

    screen: UUID
    visible: bool
    bench_chat: int | None = None
