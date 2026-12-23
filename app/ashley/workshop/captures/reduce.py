"""A capture reduced to what a screen draws. The window is cut into buckets, and a bucket keeps what happened in it, not
a sample of it: for a logic channel the first and last change, how many there were and the level after; for a value
channel the lowest and highest, the first and the last. So a pulse or a spike narrower than a bucket is still told.
`Totals` is the whole file's; `Window` one stretch of it. Times are the file's own numbers (`model.Clock`)."""

from dataclasses import dataclass, field

from .model import Channel, Clock


@dataclass
class Total:
    """One channel over the whole file. `changes` counts a logic channel's changes of level after its first; `narrowest`
    is when its shortest pulse began and how long it lasted, None without two changes. `missing` counts the values the
    file marks missing."""

    changes: int = 0
    narrowest: tuple[float, float] | None = None
    lowest: float | None = None
    highest: float | None = None
    missing: int = 0


class Totals:
    """A `Sink` that keeps a file's channels, span and totals. `first` is None until something was told."""

    def __init__(self) -> None:
        self.channels: tuple[Channel, ...] = ()
        self.clock = Clock()
        self.left_out = 0
        self.first: float | None = None
        self.last = 0.0
        self.of: list[Total] = []
        self._level: list[str | None] = []
        self._changed: list[float | None] = []

    def begin(self, channels: tuple[Channel, ...], clock: Clock, left_out: int) -> None:
        self.channels, self.clock, self.left_out = channels, clock, left_out
        self.of = [Total() for _ in channels]
        self._level = [None] * len(channels)
        self._changed = [None] * len(channels)

    def level(self, at: float, channel: int, level: str) -> None:
        before = self._level[channel]
        if before == level:
            return
        self._level[channel] = level
        if before is None:
            self._told(at)
            return
        total, since = self.of[channel], self._changed[channel]
        total.changes += 1
        if since is not None and (total.narrowest is None or at - since < total.narrowest[1]):
            total.narrowest = (since, at - since)
        self._changed[channel] = at

    def value(self, at: float, channel: int, value: float | None) -> None:
        total = self.of[channel]
        self._told(at)
        if value is None:
            total.missing += 1
            return
        if total.lowest is None or value < total.lowest:
            total.lowest = value
        if total.highest is None or value > total.highest:
            total.highest = value

    def reach(self, at: float) -> None:
        self.last = max(self.last, at)

    def _told(self, at: float) -> None:
        if self.first is None:
            self.first = self.last = at


@dataclass
class Change:
    """The changes of level in one bucket; `count` 0 where the channel's level is first told."""

    first: float
    last: float
    count: int
    level: str


@dataclass
class Spread:
    """`first` and `last` are None where that sample is missing, `lowest` and `highest` when all are."""

    at: float
    lowest: float | None
    highest: float | None
    first: float | None
    last: float | None


@dataclass
class Seen:
    """One channel in the window. `before` is the level, or the time and value, last told before it; `after` the first
    value past it."""

    before_level: str | None = None
    before: tuple[float, float | None] | None = None
    after: tuple[float, float | None] | None = None
    changes: list[Change] = field(default_factory=list[Change])
    spreads: list[Spread] = field(default_factory=list[Spread])


class Window:
    """A `Sink` that reduces `start` to `end` (both inside it) to `buckets` buckets. `past` once the file is beyond it."""

    def __init__(self, start: float, end: float, buckets: int) -> None:
        self._start, self._end, self._buckets = start, end, buckets
        self._per = buckets / (end - start) if end > start else 0.0
        self.of: list[Seen] = []
        self.past = False
        self._bucket: list[int] = []
        self._level: list[str | None] = []

    def begin(self, channels: tuple[Channel, ...], clock: Clock, left_out: int) -> None:
        self.of = [Seen() for _ in channels]
        self._bucket = [-1] * len(channels)
        self._level = [None] * len(channels)

    def level(self, at: float, channel: int, level: str) -> None:
        before, seen = self._level[channel], self.of[channel]
        if before == level or at > self._end:
            return
        self._level[channel] = level
        if at < self._start or (before is None and at == self._start):
            seen.before_level = level
            return
        count = 0 if before is None else 1
        bucket = self._in(at)
        if bucket == self._bucket[channel]:
            change = seen.changes[-1]
            change.last, change.level = at, level
            change.count += count
        else:
            self._bucket[channel] = bucket
            seen.changes.append(Change(at, at, count, level))

    def value(self, at: float, channel: int, value: float | None) -> None:
        seen = self.of[channel]
        if at < self._start:
            seen.before = (at, value)
        elif at > self._end:
            seen.after = seen.after or (at, value)
        elif (bucket := self._in(at)) != self._bucket[channel]:
            self._bucket[channel] = bucket
            seen.spreads.append(Spread(at, value, value, value, value))
        else:
            spread = seen.spreads[-1]
            spread.last = value
            if value is not None:
                spread.lowest = value if spread.lowest is None else min(spread.lowest, value)
                spread.highest = value if spread.highest is None else max(spread.highest, value)

    def reach(self, at: float) -> None:
        self.past = self.past or at > self._end

    def _in(self, at: float) -> int:
        return min(self._buckets - 1, int((at - self._start) * self._per))
