"""The simulations a model piece can be run as, data in `sims.json` beside this module: each profile is a run's purpose
(`runs.model.Run.purpose`), the `language` its script runs in, the limits its `sim.json` gives the helper (the profile's
own, `FeaLimits`, `MotionLimits` or `ToleranceLimits`, each at most what the CAD image takes) and the part `roles` it is meant for."""

import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import get_args

from ..runs import config as runs_config
from ..runs.loose import as_list, as_object
from ..runs.model import DESIGN, Language
from . import print_file

FILE = Path(__file__).with_name("sims.json")


FEA = "fea"
MOTION = "motion"
TOLERANCE = "tolerance"


@dataclass(frozen=True)
class FeaLimits:
    """`max_nodes` is the mesh a study may solve, `budget_s` the seconds the run's studies have together."""

    max_nodes: int
    budget_s: int


@dataclass(frozen=True)
class MotionLimits:
    """`max_steps` is the steps each motion may take, `budget_s` the seconds the run's motions have together."""

    max_steps: int
    budget_s: int


@dataclass(frozen=True)
class ToleranceLimits:
    """`max_corners` is the most combinations of ends a fit runs, `budget_s` the seconds they have together."""

    max_corners: int
    budget_s: int


Limits = FeaLimits | MotionLimits | ToleranceLimits
LIMITS: Mapping[str, type[Limits]] = {FEA: FeaLimits, MOTION: MotionLimits, TOLERANCE: ToleranceLimits}
"""The profiles the CAD image runs, each with the shape of its limits."""


@dataclass(frozen=True)
class Sim:
    language: Language
    limits: Limits
    roles: tuple[str, ...]


def load(path: Path = FILE) -> Mapping[str, Sim]:
    """The profiles of `path` by name. Raises ValueError for a profile named as a design run is or not in `LIMITS`, one
    of another shape, a language `runs.json` has no profile for, a limit that is not a positive integer, or a role `print.json` lacks."""
    raw = as_object(json.loads(path.read_text(encoding="utf-8")))
    if not raw or DESIGN in raw:
        raise ValueError(f"sims.json holds profiles by name, none of them {DESIGN!r}")
    languages = runs_config.load().languages
    roles = as_list(json.loads(print_file.FILE.read_text(encoding="utf-8"))["roles"]) or []
    return {name: _sim(name, value, list(languages), roles) for name, value in raw.items()}


def _sim(name: str, raw: object, languages: list[str], roles: list[object]) -> Sim:
    shape = LIMITS.get(name)
    if shape is None:
        raise ValueError(f"simulation {name!r}: the profiles are {list(LIMITS)}")
    limit_keys = [f.name for f in fields(shape)]
    keys = ["language", *limit_keys, "roles"]
    found = as_object(raw)
    if found is None or set(found) != set(keys):
        raise ValueError(f"simulation {name!r}: give exactly {keys}")
    known: tuple[Language, ...] = get_args(Language)
    language: Language | None = None
    for one in known:
        if str(one) == found["language"] and str(one) in languages:
            language = one
    if language is None:
        raise ValueError(f"simulation {name!r}: runs.json has no language {found['language']!r}")
    limits = {key: n for key in limit_keys if type(n := found[key]) is int and n >= 1}
    if len(limits) != len(limit_keys):
        raise ValueError(f"simulation {name!r}: {' and '.join(limit_keys)} are positive integers")
    meant = as_list(found["roles"])
    if not meant or any(role not in roles for role in meant):
        raise ValueError(f"simulation {name!r}: roles are some of print.json's {roles}")
    return Sim(language, shape(**limits), tuple(str(role) for role in meant))


SIMS = load()


def file_text(profile: str) -> str:
    """The `sim.json` a run for `profile` starts with."""
    return json.dumps({"profile": profile, **asdict(SIMS[profile].limits)}, separators=(",", ":"))
