"""A capture piece's body (kind `capture`, format `capture`): a reference to the file piece its samples are in, never the
samples. One JSON object of `file` (the id of a `file` piece on the same bench) and, optionally, what the file leaves
out: `sample_rate` (samples a second, for a file that states no time) and `channels`, each `{"name"}` as the file names
it with a `label` (what it is, "SCL") and a `unit`. What the file states is never overridden (`api.captures`). The
formats read are `captures.read.format_of`'s. An empty body is a draft and passes."""

import json
import math
from dataclasses import dataclass

from .captures.model import MAX_CHANNELS, MAX_NAME
from .json_shape import list_of, object_of

MAX_UNIT = 20
MAX_RATE = 1e15


@dataclass(frozen=True)
class Named:
    """What the body says of one channel; None where it says nothing."""

    label: str | None = None
    unit: str | None = None


@dataclass(frozen=True)
class CaptureRef:
    file: int
    sample_rate: float | None
    channels: dict[str, Named]


def reference_of(body: str) -> CaptureRef | None:
    """What `body` names; None when it is empty or outside the shape above."""
    try:
        raw = object_of(json.loads(body))
    except (ValueError, RecursionError):
        return None
    if raw is None or not {"file"} <= set(raw) <= {"file", "sample_rate", "channels"}:
        return None
    file, rate = raw["file"], raw.get("sample_rate")
    channels = _channels(raw.get("channels", []))
    if type(file) is not int or file < 1 or channels is None:
        return None
    if rate is None:
        return None if "sample_rate" in raw else CaptureRef(file, None, channels)
    if not isinstance(rate, (int, float)) or isinstance(rate, bool) or not math.isfinite(rate) or not 0 < rate <= MAX_RATE:
        return None
    return CaptureRef(file, float(rate), channels)


def _channels(raw: object) -> dict[str, Named] | None:
    listed = list_of(raw)
    if listed is None or len(listed) > MAX_CHANNELS:
        return None
    found: dict[str, Named] = {}
    for item in listed:
        one = object_of(item)
        if one is None or not {"name"} < set(one) <= {"name", "label", "unit"}:
            return None
        name, label, unit = one["name"], one.get("label"), one.get("unit")
        if not _text(name, MAX_NAME) or not isinstance(name, str) or name in found:
            return None
        if ("label" in one and not _text(label, MAX_NAME)) or ("unit" in one and not _text(unit, MAX_UNIT)):
            return None
        found[name] = Named(None if label is None else str(label), None if unit is None else str(unit))
    return found


def _text(value: object, most: int) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value) <= most


def well_formed(body: str) -> bool:
    """Whether `body` is empty (a draft) or a reference of the shape above."""
    return not body.strip() or reference_of(body) is not None


def renumbered(body: str, ids: dict[int, int]) -> str | None:
    """`body` naming the file piece's new id (`ids`, old to new), as carried to another bench; `body` itself when it
    names none, None when `ids` does not hold it."""
    ref = reference_of(body)
    if ref is None:
        return body
    if ref.file not in ids:
        return None
    return json.dumps({**json.loads(body), "file": ids[ref.file]}, ensure_ascii=False)
