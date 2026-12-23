"""A chart piece's body (kind `chart`, format `chart`), drawn by the client: one JSON object of `type` (`line`, `bar` or
`scatter`), `x`, `y`, `series`, and optionally `note` and `source` (text).
- `x`: `{"type", "label", "unit"}`, `type` one of `number`, `time` or `category`; a bar chart's is `category`. A
  time or category axis may leave `unit` out.
- `y`: `{"label", "unit"}`.
- `series`: each `{"name", "points"}`, names distinct; `points` a list of `[x, y]` pairs. `x` is a finite number, a date
  `YYYY-MM-DD` with an optional `THH:MM[:SS]` and no zone, or a category's name, as the x axis's `type` says. `y` is a
  finite number, or null for a value that is missing, which the chart leaves as a gap. A line or bar series names each
  x once, and at least one y is a number.
A label is never empty; a unit is "" when there is none. The counts and lengths are `chart.json`'s. An empty body is a
draft and passes."""

import json
import math
import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from .json_shape import list_of, object_of

DATA = Path(__file__).with_name("chart.json")
_LIMITS: Any = json.loads(DATA.read_text())
MAX_SERIES = int(_LIMITS["max_series"])
MAX_POINTS = int(_LIMITS["max_points"])
MAX_BAR_CATEGORIES = int(_LIMITS["max_bar_categories"])
MAX_LABEL = int(_LIMITS["max_label_chars"])
MAX_UNIT = int(_LIMITS["max_unit_chars"])
MAX_TEXT = int(_LIMITS["max_text_chars"])
_LARGEST = 1e15
_TIME = re.compile(r"\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}(:\d{2})?)?")


def _text(value: object, most: int, least: int = 1) -> bool:
    return isinstance(value, str) and least <= len(value.strip()) and len(value) <= most


def _number(value: object) -> bool:
    if type(value) is int:
        return abs(value) <= _LARGEST
    return type(value) is float and math.isfinite(value) and abs(value) <= _LARGEST


def _time(value: object) -> bool:
    if not isinstance(value, str) or not _TIME.fullmatch(value):
        return False
    try:
        datetime.fromisoformat(value)
    except ValueError:
        return False
    return True


def _category(value: object) -> bool:
    return _text(value, MAX_LABEL)


_X: dict[str, Callable[[object], bool]] = {"number": _number, "time": _time, "category": _category}


def _axis(raw: object, fields: frozenset[str]) -> dict[str, object] | None:
    axis = object_of(raw)
    if axis is not None and axis.get("type") in ("time", "category"):
        axis = {"unit": "", **axis}
    if axis is None or frozenset(axis) != fields:
        return None
    return axis if _text(axis["label"], MAX_LABEL) and _text(axis["unit"], MAX_UNIT, least=0) else None


def _points(raw: object, is_x: Callable[[object], bool], once: bool) -> list[tuple[object, object]] | None:
    listed = list_of(raw)
    if listed is None or not 1 <= len(listed) <= MAX_POINTS:
        return None
    got: list[tuple[object, object]] = []
    for item in listed:
        pair = list_of(item)
        if pair is None or len(pair) != 2 or not is_x(pair[0]) or not (pair[1] is None or _number(pair[1])):
            return None
        got.append((pair[0], pair[1]))
    return None if once and len({x for x, _ in got}) != len(got) else got


def _series(raw: object, is_x: Callable[[object], bool], once: bool) -> list[tuple[object, object]] | None:
    """Every series' points in one list; None when a series is not of the shape."""
    listed = list_of(raw)
    if listed is None or not 1 <= len(listed) <= MAX_SERIES:
        return None
    names: set[object] = set()
    every: list[tuple[object, object]] = []
    for item in listed:
        one = object_of(item)
        if one is None or set(one) != {"name", "points"} or not _text(one["name"], MAX_LABEL):
            return None
        points = _points(one["points"], is_x, once)
        if points is None or one["name"] in names:
            return None
        names.add(one["name"])
        every += points
    return every


def well_formed(body: str) -> bool:
    """Whether `body` is empty or a chart of the shape above."""
    if not body.strip():
        return True
    try:
        raw = object_of(json.loads(body))
    except ValueError:
        return False
    if raw is None or not {"type", "x", "y", "series"} <= set(raw) <= {"type", "x", "y", "series", "note", "source"}:
        return False
    kind, x, y = raw["type"], _axis(raw["x"], frozenset(("type", "label", "unit"))), _axis(raw["y"], frozenset(("label", "unit")))
    if kind not in ("line", "bar", "scatter") or x is None or y is None:
        return False
    across = x["type"]
    if not isinstance(across, str) or across not in _X or (kind == "bar" and across != "category"):
        return False
    if not all(_text(raw[k], MAX_TEXT) for k in ("note", "source") if k in raw):
        return False
    points = _series(raw["series"], _X[across], once=kind != "scatter")
    if points is None or all(value is None for _, value in points):
        return False
    return kind != "bar" or len({name for name, _ in points}) <= MAX_BAR_CATEGORIES
