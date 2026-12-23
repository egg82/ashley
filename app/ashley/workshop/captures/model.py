"""What a capture file's reader tells and to whom. A reader (`vcd`, `sigrok_csv`, `xy_csv`) is fed the file's bytes in
order and tells a `Sink` the channels once, then each value at its time. Times are the file's own numbers (`Clock` turns
them into seconds), never decreasing."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

_RAW: Any = json.loads(Path(__file__).with_name("captures.json").read_text())
MAX_BYTES = int(_RAW["max_bytes"])
MAX_SECONDS = float(_RAW["max_seconds"])
MAX_LINE = int(_RAW["max_line_bytes"])
MAX_CHANNELS = int(_RAW["max_channels"])
MAX_VARS = int(_RAW["max_vars"])
MAX_SCOPE_DEPTH = int(_RAW["max_scope_depth"])
MAX_NAME = int(_RAW["max_name_chars"])
MAX_MARKS = int(_RAW["max_marks"])
BUCKETS = int(_RAW["buckets"])
MAX_BUCKETS = int(_RAW["max_buckets"])
AT_ONCE = int(_RAW["at_once"])
KEPT_SUMMARIES = int(_RAW["kept_summaries"])

FileFormat = Literal["vcd", "sigrok_csv", "xy_csv"]
Sort = Literal["logic", "value"]


class Damaged(Exception):
    """The file breaks its own format here; what was told before stands."""


@dataclass(frozen=True)
class Channel:
    """One channel as the file states it. `sort` is `logic` (levels `0`, `1`, `x`, `z`) or `value` (numbers); `unit` is
    None when the file states none; a `stepped` value holds until the next one, any other is a sample."""

    name: str
    sort: Sort
    unit: str | None = None
    stepped: bool = False


@dataclass(frozen=True)
class Clock:
    """One of the file's time numbers is `num / den` seconds; `den` None when the file states no time unit, and then
    `counts_samples` says whether the number is a sample's place in the file."""

    num: int = 1
    den: int | None = None
    counts_samples: bool = False


class Sink(Protocol):
    def begin(self, channels: tuple[Channel, ...], clock: Clock, left_out: int) -> None:
        """The channels, `left_out` more being in the file and not told."""
        ...

    def level(self, at: float, channel: int, level: str) -> None: ...

    def value(self, at: float, channel: int, value: float | None) -> None:
        """A number, or None for one the file marks missing."""
        ...

    def reach(self, at: float) -> None:
        """The capture lasts at least until `at`."""
        ...


class Reader(Protocol):
    def feed(self, data: bytes) -> None:
        """Read on. Raises Damaged."""
        ...

    def finish(self) -> None:
        """The file has ended. Raises Damaged when it ends where its format does not allow."""
        ...


def named(raw: bytes) -> str:
    text = "".join(c if c.isprintable() else "\ufffd" for c in raw.decode("utf-8", "replace")).strip()
    return text[:MAX_NAME]


class Lines:
    """The whole lines of bytes fed in pieces, without their line ends."""

    def __init__(self) -> None:
        self._rest = b""

    def feed(self, data: bytes) -> list[bytes]:
        lines = (self._rest + data).split(b"\n")
        self._rest = lines.pop()
        if len(self._rest) > MAX_LINE:
            raise Damaged("a line is too long")
        return lines

    def last(self) -> list[bytes]:
        rest, self._rest = self._rest, b""
        return [rest] if rest.strip() else []
