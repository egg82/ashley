"""The Live service (`ashley.services`): what the open screens should know changed, right now (`decisions.md`, "Open
screens learn what changed through Live"). Publishers call `publish` and never wait on it; each screen holds a
`Subscription`. Tunables are data, `live.json` beside this module: `queue_size`, the events one screen may fall behind
by before it is told to resync; `heartbeat_s`, the longest a stream goes without a byte; `stream_s`, how long one
stream stays open before the screen reconnects (and its session is checked again); `thinking_at_most_s`, how long a
screen shows her thinking without hearing the turn end; `reconnect_max_s`, the longest wait between attempts to
reach the database's notifications; `pending_size`, the events one process may hold unsent before it drops new ones;
`present_s`, how long after its last heartbeat a person's open screen still counts as open (`ashley.live.screens`);
`feed_s`, how long a camera's live feed stays on a screen before it leaves on its own; `piece_still_s`, how long a
camera piece that shows stills waits before the next one; `piece_check_s`, how often a camera piece's live feed is asked
for again (and a print piece's queue entry), and how often an open one checks its camera may still be shown; `handback_s`, how long the kiosk's
takeover stays up after the feed is quiet before it hands the screen back; `card_s`, how long a card beside her words
stays open on the kiosk before it folds to a chip; `board_rows`, the most lines the kiosk's board of what she did
lately holds."""

import json
from abc import abstractmethod
from dataclasses import dataclass, fields
from pathlib import Path

from ..services import Service
from .events import Event, Watcher
from .fanout import Subscription

FILE = Path(__file__).with_name("live.json")


class LiveUnavailable(Exception):
    """No feed is wired, so a screen must look for itself."""


@dataclass(frozen=True)
class Config:
    queue_size: int
    heartbeat_s: float
    stream_s: float
    thinking_at_most_s: float
    reconnect_max_s: float
    pending_size: int
    present_s: float
    feed_s: float
    piece_still_s: float
    piece_check_s: float
    handback_s: float
    card_s: float
    arrange_idle_s: float
    board_rows: int

    def __post_init__(self) -> None:
        timings = (self.heartbeat_s, self.stream_s, self.thinking_at_most_s, self.reconnect_max_s, self.present_s, self.feed_s, self.piece_still_s, self.piece_check_s, self.handback_s,
                   self.card_s, self.arrange_idle_s)
        if self.queue_size < 2 or self.pending_size < 1 or self.board_rows < 1 or min(timings) <= 0:
            raise ValueError("live timings, pending_size and board_rows must be positive, queue_size at least 2")


def load() -> Config:
    """The tunables shipped in `live.json`. Raises ValueError when one is missing, unknown or out of range."""
    raw = json.loads(FILE.read_text())
    names = {f.name for f in fields(Config)}
    if set(raw) != names:
        raise ValueError(f"live.json has exactly {sorted(names)}")
    return Config(int(raw["queue_size"]), float(raw["heartbeat_s"]), float(raw["stream_s"]),
                  float(raw["thinking_at_most_s"]), float(raw["reconnect_max_s"]), int(raw["pending_size"]), float(raw["present_s"]),
                  float(raw["feed_s"]), float(raw["piece_still_s"]), float(raw["piece_check_s"]), float(raw["handback_s"]), float(raw["card_s"]),
                  float(raw["arrange_idle_s"]), int(raw["board_rows"]))


class Live(Service):
    @classmethod
    def null(cls) -> "Live":
        return NullLive()

    @abstractmethod
    def publish(self, event: Event) -> None:
        """Hand `event` to every open screen, on any pod of either site, that may be shown it. Never waits and never
        raises: a lost event costs a screen a refetch, never a turn."""

    @abstractmethod
    def subscribe(self, viewer: Watcher) -> Subscription:
        """A subscription for one screen of `viewer`'s, fed between entering and leaving it with what `viewer` may be
        shown (`events.shown_to`), and a resync whenever something may have been missed. Raises LiveUnavailable."""


class NullLive(Live):
    """What an unwired process sees: nothing is published, and no screen can subscribe, so it falls back to looking
    for itself instead of waiting on a feed that never speaks."""

    def publish(self, event: Event) -> None:
        pass

    def subscribe(self, viewer: Watcher) -> Subscription:
        raise LiveUnavailable("no live feed is wired")
