"""A stored capture file read for a screen: streamed from the object store a chunk at a time, never held whole, each
chunk parsed off the event loop. A file is read once for its totals, kept in this process by its hash (they are derived
from the bytes, so another pod reads them again), and once per window asked."""

import asyncio
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from ... import services
from ...files.store import ObjectStore, StoreUnavailable
from . import sigrok_csv, vcd, xy_csv
from .model import (AT_ONCE, BUCKETS, KEPT_SUMMARIES, MAX_BUCKETS, MAX_BYTES, MAX_MARKS, MAX_SECONDS, Channel, Clock, Damaged, FileFormat,
                    Reader, Sink)
from .reduce import Seen, Total, Totals, Window

Failure = Literal["unread", "too_large", "too_slow", "gone", "unreachable"]
_HEAD = 4096
_SLICE = 256 * 1024


@dataclass(frozen=True)
class Summary:
    """The whole file. `whole` is False when it broke its format after `last`. `first` is None when it holds nothing."""

    made_as: FileFormat
    channels: tuple[Channel, ...]
    clock: Clock
    left_out: int
    first: float | None
    last: float
    totals: tuple[Total, ...]
    whole: bool


@dataclass(frozen=True)
class Read:
    summary: Summary
    start: float
    end: float
    seen: tuple[Seen, ...]


Bounds = Callable[[Summary], tuple[float, float]]
"""The window asked, in the file's own numbers, once its summary is known."""

_kept: OrderedDict[str, Summary] = OrderedDict()
_turn = asyncio.Semaphore(AT_ONCE)


def format_of(head: bytes) -> FileFormat | None:
    """The format the file's first bytes state, None for any other."""
    if head.startswith(sigrok_csv.START):
        return "sigrok_csv"
    line = head.split(b"\n", 1)[0].split(b",")
    if [part.strip() for part in line] == [xy_csv.START, xy_csv.KIND]:
        return "xy_csv"
    words = head.split(None, 1)
    return "vcd" if words and words[0] in vcd.STARTS else None


def _reader(made_as: FileFormat, sink: Sink) -> Reader:
    if made_as == "vcd":
        return vcd.Vcd(sink)
    return sigrok_csv.SigrokCsv(sink) if made_as == "sigrok_csv" else xy_csv.XyCsv(sink)


def forget() -> None:
    """Drop every summary kept."""
    _kept.clear()


async def _pass(key: str, size: int, made_as: FileFormat, sink: Sink, enough: Callable[[], bool]) -> bool:
    """Feed the file to `sink` until it ends, breaks its format or `enough`; whether it kept to its format."""
    stream = await services.get(ObjectStore).stream(key, 0, size - 1)
    if stream is None:
        raise FileNotFoundError(key)
    reader = _reader(made_as, sink)
    try:
        async for chunk in stream:
            for at in range(0, len(chunk), _SLICE):
                await asyncio.to_thread(reader.feed, chunk[at:at + _SLICE])
                if enough():
                    return True
        await asyncio.to_thread(reader.finish)
    except Damaged:
        return False
    finally:
        close = getattr(stream, "aclose", None)
        if close is not None:
            await close()
    return True


async def _head(key: str, size: int) -> bytes:
    stream = await services.get(ObjectStore).stream(key, 0, min(size, _HEAD) - 1)
    if stream is None:
        raise FileNotFoundError(key)
    return b"".join([chunk async for chunk in stream])


async def _summary(key: str, size: int) -> Summary | None:
    kept = _kept.get(key)
    if kept is not None:
        _kept.move_to_end(key)
        return kept
    made_as = format_of(await _head(key, size))
    if made_as is None:
        return None
    totals = Totals()
    whole = await _pass(key, size, made_as, totals, lambda: False)
    summary = Summary(made_as, totals.channels, totals.clock, totals.left_out, totals.first, totals.last,
                      tuple(totals.of), whole)
    _kept[key] = summary
    while len(_kept) > KEPT_SUMMARIES:
        _kept.popitem(last=False)
    return summary


async def _read(key: str, size: int, bounds: Bounds, buckets: int) -> Read | None:
    async with _turn:
        summary = await _summary(key, size)
        if summary is None:
            return None
        start, end = bounds(summary)
        if summary.first is None:
            return Read(summary, start, end, ())
        most = max(1, MAX_MARKS // max(1, len(summary.channels)))
        window = Window(start, end, max(1, min(buckets, MAX_BUCKETS, most)))
        await _pass(key, size, summary.made_as, window, lambda: window.past)
        return Read(summary, start, end, tuple(window.of))


async def read(key: str, size: int, bounds: Bounds, buckets: int = BUCKETS,
               seconds: float = MAX_SECONDS) -> Read | Failure:
    """The `size` bytes under `key` reduced to about `buckets` stretches of the window `bounds` answers. A `Failure`:
    `unread` (none of the formats here), `too_large`, `too_slow` (not read within `seconds`), `gone`, `unreachable`."""
    if size > MAX_BYTES:
        return "too_large"
    try:
        async with asyncio.timeout(seconds):
            return await _read(key, size, bounds, buckets) or "unread"
    except TimeoutError:
        return "too_slow"
    except FileNotFoundError:
        return "gone"
    except StoreUnavailable:
        return "unreachable"
