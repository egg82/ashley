"""The motion sweep `ashley_cad.show` runs for each `motion(...)` a script declares: every position of the declared
motion, the volume each pair of parts shares there and the smallest clearance of a pair that shares none. The result is the
report's `motion` section and the check `motion_overlap:<name>`.

Motions are swept only in a run whose `sim.json` asks for the profile `motion` (`ashley_cad.limits`). In any other run each
declared motion is listed as `not_asked`."""

import itertools
import math
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from ashley_cad import ROUNDING, _boxes_meet, _overlap

PROFILE = "motion"
MAX_STEPS = 1440
"""The most steps `sim.json` may give each motion. Measured under the sandbox's 1 GiB and one CPU, on a workstation: a
two-part printed hinge took 15 s at 720 steps and 30 s at 1440, a fifth of the 40 s to spare. Memory does not bind: the
most seen on any pair was 642 MiB. A pair with many faces takes seconds a position and is held by the budget instead."""


@dataclass(frozen=True)
class Motion:
    name: str
    parts: tuple[str, ...]
    at: Callable[[float], Any]
    steps: int
    span: tuple[float, float]


@dataclass(frozen=True)
class MotionLimits:
    max_steps: int
    budget_s: int


class _Skip(Exception):
    """A motion that has no answer."""

    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(detail)
        self.reason, self.detail = reason, detail


def _placements(declared: Motion, positions: Sequence[float]) -> list[dict[str, Any]]:
    """The Location of each moving part at each position."""
    import build123d as bd

    found = []
    for x in positions:
        got = declared.at(x)
        placed = got if isinstance(got, dict) else dict.fromkeys(declared.parts, got)
        if set(placed) != set(declared.parts) or not all(isinstance(v, bd.Location) for v in placed.values()):
            raise ValueError(f"motion {declared.name!r}: at({x:g}) gives a Location, or a dict with one for each of "
                             f"{list(declared.parts)}")
        found.append(placed)
    return found


def _same_place(a: Any, b: Any) -> bool:
    one, two = a.wrapped.Transformation(), b.wrapped.Transformation()
    return all(abs(one.Value(row, column) - two.Value(row, column)) <= 1e-7 for row in (1, 2, 3) for column in (1, 2, 3, 4))


def _largest_step(placed: Sequence[dict[str, Any]], shapes: dict[str, Any]) -> tuple[float, float]:
    """The furthest a corner of a moving part's bounding box, so at least as far as any of its points, goes between two
    positions, and the most a part turns, in degrees."""
    from OCP.gp import gp_Pnt

    moved, turned = 0.0, 0.0
    for name in placed[0]:
        box = shapes[name].bounding_box()
        corners = [gp_Pnt(*c) for c in itertools.product((box.min.X, box.max.X), (box.min.Y, box.max.Y), (box.min.Z, box.max.Z))]
        for before, after in itertools.pairwise(placed):
            one, two = before[name].wrapped.Transformation(), after[name].wrapped.Transformation()
            moved = max(moved, *(c.Transformed(one).Distance(c.Transformed(two)) for c in corners))
            turned = max(turned, abs(math.degrees(two.Multiplied(one.Inverted()).GetRotation().GetRotationAngle())))
    return moved, turned


def _box_gap(a: Any, b: Any) -> float:
    """A distance the two shapes are at least apart: that between their bounding boxes."""
    x, y = a.bounding_box(), b.bounding_box()
    return math.hypot(*(max(0.0, getattr(x.min, k) - getattr(y.max, k), getattr(y.min, k) - getattr(x.max, k)) for k in "XYZ"))


def _moved(shapes: dict[str, Any], place: dict[str, Any]) -> dict[str, Any]:
    return {name: shape.moved(place[name]) if name in place else shape for name, shape in shapes.items()}


def _clearance(shapes: dict[str, Any], positions: Sequence[float], placed: Sequence[dict[str, Any]],
               pairs: Sequence[tuple[str, str]], deadline: float) -> tuple[dict[str, Any] | None, str | None]:
    """The smallest distance between the two parts of any of `pairs` (0 where they touch) and where, and None; or no
    number and `over_time` when the budget ran out first, since the smallest of some positions is not the smallest."""
    near: dict[tuple[str, str], tuple[float, float]] = {}
    longest = 0.0
    for x, place in zip(positions, placed):
        now = _moved(shapes, place)
        for pair in pairs:
            begun = time.monotonic()
            if begun + longest > deadline:
                return None, "over_time"
            a, b = now[pair[0]], now[pair[1]]
            if pair not in near or _box_gap(a, b) < near[pair][0]:
                distance = float(a.distance_to(b))
                if pair not in near or distance < near[pair][0]:
                    near[pair] = (distance, x)
            longest = max(longest, time.monotonic() - begun)
    if not near:
        return None, None
    (a_name, b_name), (distance, x) = min(near.items(), key=lambda item: item[1][0])
    return {"a": a_name, "b": b_name, "mm": round(distance, ROUNDING), "at": x}, None


def _sweep(declared: Motion, shapes: dict[str, Any], allowed: MotionLimits,
           deadline: float) -> tuple[dict[str, Any], Callable[[], None]]:
    """The `motion` entry of one solved motion, or `_Skip` for why there is no answer, and what fills in its `clearance`
    afterwards, so that no motion goes unswept for another's clearance. A pair is looked at when its two parts move
    against each other at some position; one that moves as one piece is as drawn throughout."""
    import build123d as bd

    started = time.monotonic()
    if declared.steps > allowed.max_steps:
        raise _Skip("too_many_steps", f"{declared.steps} steps are over the {allowed.max_steps} a motion may take here")
    first, last = declared.span
    positions = [first + (last - first) * i / declared.steps for i in range(declared.steps + 1)]
    placed = _placements(declared, positions)
    still = bd.Location()
    pairs = [(a, b) for a, b in itertools.combinations(shapes, 2)
             if not all(_same_place(p.get(a, still), p.get(b, still)) for p in placed)]
    if not pairs:
        raise _Skip("nothing_to_hit", "no part shown moves against another")
    hits: dict[tuple[str, str], dict[str, Any]] = {}
    longest = 0.0
    for i, (x, place) in enumerate(zip(positions, placed)):
        now = _moved(shapes, place)
        for pair in pairs:
            begun = time.monotonic()
            if begun + longest > deadline:
                raise _Skip("over_time", f"the {allowed.budget_s} s the run's motions have ran out with {i} of "
                                         f"{len(positions)} positions looked at, so none of it is reported; give fewer "
                                         "steps or simpler parts")
            a, b = now[pair[0]], now[pair[1]]
            shared = _overlap(a, b) if _boxes_meet(a, b) else None
            if shared is not None:
                hit = hits.setdefault(pair, {"first": x, "volume_mm3": 0.0})
                hit["last"] = x
                if shared[0] > hit["volume_mm3"]:
                    hit["volume_mm3"], hit["at"] = shared[0], x
            longest = max(longest, time.monotonic() - begun)
    found = []
    for a, b in hits:
        drawn = _overlap(shapes[a], shapes[b]) if _boxes_meet(shapes[a], shapes[b]) else None
        found.append({"a": a, "b": b, **hits[a, b], "drawn_volume_mm3": 0.0 if drawn is None else drawn[0]})
    moved, turned = _largest_step(placed, shapes)
    entry = {"name": declared.name, "parts": list(declared.parts), "skip_reason": None, "steps": declared.steps,
             "span": [first, last], "largest_step_mm": round(moved, ROUNDING), "largest_step_deg": round(turned, ROUNDING),
             "overlaps": found, "clearance": None, "clearance_skipped": None,
             "seconds": round(time.monotonic() - started, 2)}

    def clear() -> None:
        begun = time.monotonic()
        entry["clearance"], entry["clearance_skipped"] = _clearance(
            shapes, positions, placed, [p for p in pairs if p not in hits], deadline)
        entry["seconds"] = round(entry["seconds"] + time.monotonic() - begun, 2)

    return entry, clear


def run(motions: Sequence[Motion], shapes: dict[str, Any], forms: dict[str, str], allowed: Any) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The report's `motion` section, one entry for each declared motion in order, and each solved one's check, which
    rests on the form of every reference part shown, as `_apart_checks` does for a pair."""
    entries: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []
    deadline = time.monotonic() + allowed.budget_s if isinstance(allowed, MotionLimits) else 0.0
    clearances: list[Callable[[], None]] = []
    for declared in motions:
        try:
            if not isinstance(allowed, MotionLimits):
                raise _Skip("not_asked", "this run asked for no motion sweep, so nothing was moved")
            entry, clear = _sweep(declared, shapes, allowed, deadline)
            entries.append(entry)
            clearances.append(clear)
            checks.append({"name": f"motion_overlap:{declared.name}",
                           "actual": max((o["volume_mm3"] for o in entry["overlaps"]), default=0.0), "op": "==",
                           "target": 0.0, "tolerance": 0.0, "rests_on": sorted(set(forms.values()))})
        except _Skip as e:
            entries.append({"name": declared.name, "parts": list(declared.parts), "skip_reason": e.reason,
                            "detail": e.detail})
    for clear in clearances:
        clear()
    return {"motions": entries}, checks
