"""The tolerance fit `ashley_cad.show` runs in a tolerance run: the script again at each corner of the ranges read through
`ashley_cad.real`, each check compared by name with the run at the middle values. `measured` stays at the middle at every
corner, so what is designed from it holds still while the object it has to fit changes. The result is the report's
`tolerance` section; the design's files and checks stay the middle run's.

Only the ends of each range are looked at, never a value between them. The print check is not compared: it looks at the
made parts, which are the middle run's at every corner. No motion is swept and no study solved in a tolerance run."""

import itertools
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

PROFILE = "tolerance"
MAX_CORNERS = 256
"""The most corners `sim.json` may ask for. Measured under the sandbox's 1 GiB and one CPU, on a workstation: a corner
took 4 ms for a sleeve on a shaft, 0.5 s for a joined and bored 78 kB STL and 1.2 s for a 174 kB one, so on a real model
the budget binds first."""
MAX_LISTED = 4
"""The most corners any one list names, beside how many there are: the app drops a report over its file limit."""
DIGITS = 9


@dataclass(frozen=True)
class ToleranceLimits:
    max_corners: int
    budget_s: int


@dataclass(frozen=True)
class Seen:
    """What one run of the script found: its checks, and the names it read through `real`."""

    checks: Sequence[dict[str, Any]]
    real: Sequence[str]


def _holds(check: dict[str, Any]) -> bool:
    """As the app judges a check (`workshop.model_report.holds`)."""
    actual, op, target, slack = check["actual"], check["op"], check["target"], check["tolerance"]
    if op == "==":
        return abs(actual - target) <= slack
    if op == "<=":
        return actual <= target + slack
    if op == ">=":
        return actual >= target - slack
    if op == "<":
        return actual < target + slack
    return actual > target - slack


def _listed(name: str, total: str, found: Sequence[Any]) -> dict[str, Any]:
    return {name: list(found[:MAX_LISTED]), total: len(found)}


def _compared(middle: Seen, corners: Sequence[tuple[dict[str, float], Seen]], whole: bool) -> list[dict[str, Any]]:
    """One entry for each check any run made. It holds only if `whole` (every corner was built and none read a ranged name
    that was not varied), it holds at the middle and each corner made it and it held."""
    at_middle = {c["name"]: c for c in middle.checks}
    by_corner = [(at, {c["name"]: c for c in seen.checks}) for at, seen in corners]
    found = []
    for name in dict.fromkeys([*at_middle, *(n for _, made in by_corner for n in made)]):
        first = at_middle.get(name)
        fails = [at for at, made in by_corner if name in made and not _holds(made[name])]
        absent = [at for at, made in by_corner if name not in made]
        held = None if first is None else _holds(first)
        rests = dict.fromkeys(n for c in [first, *(made.get(name) for _, made in by_corner)] if c for n in c["rests_on"])
        found.append({"name": name, "rests_on": list(rests), "middle": held,
                      "holds": whole and held is True and not fails and not absent,
                      **_listed("fails_at", "fails_total", fails), **_listed("absent_at", "absent_total", absent)})
    return found


def run(middle: Seen, rows: dict[str, dict[str, Any]], at_corner: Callable[[dict[str, float]], Seen],
        allowed: ToleranceLimits) -> dict[str, Any]:
    """The report's `tolerance` section for a script whose run at the middle values found `middle`, over the facts `rows`.
    `at_corner` runs the script with `real` answering the given values, and raises when it cannot be built there."""
    ranged = {n: float(r["tolerance"]) for n, r in rows.items() if r.get("kind") != "choice" and r.get("tolerance")}
    varied = [n for n in middle.real if n in ranged]
    ends = [(round(float(rows[n]["value"]) - ranged[n], DIGITS), round(float(rows[n]["value"]) + ranged[n], DIGITS))
            for n in varied]
    count = 2 ** len(varied) if varied else 0
    skip, detail = None, None
    if not varied:
        skip, detail = "nothing_ranged", "no measurement with a tolerance was read through real()"
    elif count > allowed.max_corners:
        skip = "too_many_corners"
        detail = (f"{len(varied)} ranged measurements ({', '.join(varied)}) have {count} corners, over the "
                  f"{allowed.max_corners} a fit may run here, so none was run")
    built: list[tuple[dict[str, float], Seen]] = []
    failed: list[dict[str, Any]] = []
    late: list[dict[str, float]] = []
    deadline, longest = time.monotonic() + allowed.budget_s, 0.0
    for values in [] if skip else itertools.product(*ends):
        at = dict(zip(varied, values))
        begun = time.monotonic()
        if begun + longest > deadline:
            late.append(at)
            continue
        try:
            built.append((at, at_corner(at)))
        except Exception as e:
            failed.append({"at": at, "error": f"{type(e).__name__}: {e}"[:200]})
        longest = max(longest, time.monotonic() - begun)
    unvaried = sorted({n for _, seen in built for n in seen.real if n in ranged and n not in varied})
    return {"skip_reason": skip, "detail": detail,
            "varied": [{"name": n, "low": low, "high": high, "guessed": rows[n].get("source") == "guessed"}
                       for n, (low, high) in zip(varied, ends)],
            "exact": [n for n in middle.real if n not in ranged],
            "unvaried": unvaried, "corners": count, "built": len(built),
            **_listed("not_built", "not_built_total", failed), **_listed("over_time", "over_time_total", late),
            "checks": [] if skip else _compared(middle, built, len(built) == count and not unvaried)}
