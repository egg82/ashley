"""Wire models for a capture piece (`api.captures`)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class CaptureEdges(BaseModel):
    """A logic channel's changes of level in one stretch of the window: when the first and the last were, how many, and
    the level after them (`0`, `1`, `x` unknown, `z` undriven). `count` is 0 where the channel's level is first told."""

    model_config = ConfigDict(extra="forbid")

    first_at: float
    last_at: float
    count: int
    level_after: str


class CaptureSpread(BaseModel):
    """A value channel's samples in one stretch of the window, the first at `at_time`: their lowest and highest, null when the
    file marks all of them missing, and the first and last, each null when that one is missing."""

    model_config = ConfigDict(extra="forbid")

    at_time: float
    lowest: float | None
    highest: float | None
    first_value: float | None
    last_value: float | None


class CapturePoint(BaseModel):
    """One sample beside the window: its time and value, null when missing."""

    model_config = ConfigDict(extra="forbid")

    at_time: float
    sample: float | None


class CapturePulse(BaseModel):
    """A channel's shortest time between two changes of level: when it began and how long it lasted."""

    model_config = ConfigDict(extra="forbid")

    at_time: float
    width: float


class CaptureChannel(BaseModel):
    """One channel. `name` is the file's; `label` what the piece says it is. `sort` is `logic` (`edges` in the window) or
    `value` (`spreads`). `unit` is null when neither the file nor the piece states one, and `unit_given` says it is the
    piece's. Over the whole file: `change_count` of a logic channel's level, its `narrowest` pulse, a value channel's `lowest`
    and `highest`, and how many of its samples are `missing`. In the window: `level_before` it (null when not told yet),
    and the samples just `before` and `after` it. A `stepped` channel's value holds until the next."""

    model_config = ConfigDict(extra="forbid")

    name: str
    label: str | None
    sort: Literal["logic", "value"]
    unit: str | None
    unit_given: bool
    stepped: bool
    change_count: int
    narrowest: CapturePulse | None
    lowest: float | None
    highest: float | None
    missing: int
    level_before: str | None
    before: CapturePoint | None
    after: CapturePoint | None
    edges: list[CaptureEdges]
    spreads: list[CaptureSpread]


class CaptureShown(BaseModel):
    """A capture reduced to one window. `state`: `shown`; `empty` (a capture holding no samples); `damaged` (it breaks its
    format after `span_end`, and what came before is here); `unread` (not a format this reads); `too_large`;
    `too_slow`; `gone` (the file piece is not on the bench, or its bytes are gone); `unreachable` (try again). Only the
    first three have a `made_as`, the file's format. Every time is in `time_unit`: `s`, `samples` (the file states no
    time, so a sample's place in it) or null (a number whose unit the file does not state). `time_given` says seconds
    come from the piece's sample rate, not the file. `span_start` to `span_end` is the whole capture, `window_start` to
    `window_end` what is here. `left_out` counts channels in the file that are not shown."""

    model_config = ConfigDict(extra="forbid")

    state: Literal["shown", "empty", "damaged", "unread", "too_large", "too_slow", "gone", "unreachable"]
    made_as: Literal["vcd", "sigrok_csv", "xy_csv"] | None = None
    time_unit: Literal["s", "samples"] | None = None
    time_given: bool = False
    span_start: float = 0
    span_end: float = 0
    window_start: float = 0
    window_end: float = 0
    left_out: int = 0
    channels: list[CaptureChannel] = []
