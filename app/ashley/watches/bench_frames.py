"""The bench watch's frames, compared in code (`bench_watch`): a still made into a fingerprint of `grid` by `grid` grey
cells, how many cells two fingerprints differ in by at least `cell_delta`, and what a read of the watch is given the
picture at her last look; a changed picture counts only once `min_look_s` has passed since that look. A watch's target names its camera and the longest she goes without looking (`every_s`),
which she picks between `min_every_s` and `max_every_s`. Tunables are data, `bench_watch.json` beside this module."""

import io
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PIL import Image
from pydantic import TypeAdapter, ValidationError

from .config import CONFIG as WATCHES
from .diff import Items

FILE = Path(__file__).with_name("bench_watch.json")
_OBJECT = TypeAdapter(dict[str, object])
_KEYS = ("grid", "cell_delta", "cells_changed", "min_look_s", "min_every_s", "max_every_s")


@dataclass(frozen=True)
class BenchWatchConfig:
    grid: int
    cell_delta: int
    cells_changed: int
    min_look_s: int
    min_every_s: int
    max_every_s: int


def load() -> BenchWatchConfig:
    """The tunables shipped in `bench_watch.json`. Raises ValueError when one is missing, unknown, not a positive whole
    number, out of order, or makes a fingerprint longer than a tracked text may be."""
    raw = json.loads(FILE.read_text())
    if set(raw) != set(_KEYS) or any(isinstance(raw[k], bool) or not isinstance(raw[k], int) or raw[k] <= 0 for k in _KEYS):
        raise ValueError(f"bench_watch.json has exactly {list(_KEYS)}, each a positive whole number")
    made = BenchWatchConfig(*(int(raw[k]) for k in _KEYS))
    if (made.min_look_s > made.min_every_s or made.min_every_s > made.max_every_s or made.cells_changed > made.grid ** 2
            or made.cell_delta > 255):
        raise ValueError("min_look_s is at most min_every_s, min_every_s at most max_every_s, cells_changed at most grid "
                         "squared, cell_delta at most 255")
    if 2 * made.grid ** 2 > WATCHES.max_value_chars:
        raise ValueError("a fingerprint of grid by grid cells is longer than max_value_chars")
    return made


CONFIG = load()


def fingerprint(data: bytes, grid: int) -> str:
    """The picture as `grid` by `grid` grey cells, two hex digits each. Raises ValueError for bytes that are no picture."""
    try:
        with Image.open(io.BytesIO(data)) as opened:
            cells = opened.convert("L").resize((grid, grid), Image.Resampling.BOX)
    except (OSError, ValueError, Image.DecompressionBombError) as e:
        raise ValueError("not a picture") from e
    return cells.tobytes().hex()


def cells_changed(before: str, after: str, cell_delta: int) -> int:
    """How many cells differ by at least `cell_delta`; every cell when the two are not fingerprints of one grid."""
    if len(before) != len(after):
        return max(len(before), len(after)) // 2
    try:
        old, new = bytes.fromhex(before), bytes.fromhex(after)
    except ValueError:
        return len(after) // 2
    return sum(1 for a, b in zip(old, new, strict=True) if abs(a - b) >= cell_delta)


def every_of(raw: object) -> int:
    """`every_s` as she gave it. Raises ValueError for anything but a whole number from `min_every_s` to `max_every_s`."""
    if isinstance(raw, bool) or not isinstance(raw, int) or not CONFIG.min_every_s <= raw <= CONFIG.max_every_s:
        raise ValueError(f"every_s is a whole number of seconds from {CONFIG.min_every_s} to {CONFIG.max_every_s}")
    return raw


def target_of(camera: str, every_s: int) -> str:
    """The watch's target: canonical JSON of its camera and `every_s`, so the same pair is the same target."""
    return json.dumps({"camera": camera, "every_s": every_s}, sort_keys=True, separators=(",", ":"))


def parse(target: str) -> tuple[str, int] | None:
    """The camera and `every_s` a target names; None for anything `target_of` did not write."""
    try:
        fields = _OBJECT.validate_json(target)
    except ValidationError:
        return None
    camera, every = fields.get("camera"), fields.get("every_s")
    if set(fields) != {"camera", "every_s"} or not isinstance(camera, str) or not isinstance(every, int):
        return None
    return (camera, every) if not isinstance(every, bool) and every > 0 else None


def next_items(camera: str, baseline: Items | None, frame: str, now: datetime, since: datetime,
               every_s: int) -> tuple[Items, str]:
    """What a read of the watch is, and its outcome (`baseline`, `still`, `moved` or `due`). The first read is look 0. A
    later one is the picture at her last look (the baseline as it stands, so the check is quiet) unless `frame` differs
    from it in `cells_changed` cells or more once `min_look_s` has passed since `since` (her last look, or the arming), or
    `every_s` has passed since then; then it is the next look, with `moved` saying which. A change inside the gap leaves
    the baseline as it stands, so it still counts once the gap has passed."""
    last = None if baseline is None else baseline.get(camera)
    look = None if last is None else last.get("look")
    if last is None or not isinstance(look, int) or not isinstance(last.get("frame"), str):
        return {camera: {"look": 0, "moved": False, "frame": frame}}, "baseline"
    elapsed = (now - since).total_seconds()
    moved = (elapsed >= CONFIG.min_look_s
             and cells_changed(str(last["frame"]), frame, CONFIG.cell_delta) >= CONFIG.cells_changed)
    if not moved and elapsed < every_s:
        return {camera: dict(last)}, "still"
    return {camera: {"look": look + 1, "moved": moved, "frame": frame}}, "moved" if moved else "due"
