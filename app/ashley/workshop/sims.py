"""The simulations a model piece can be run as, data in `sims.json` beside this module: each profile is a run's purpose
(`runs.model.Run.purpose`), the `language` its script runs in, the limits its `sim.json` gives the helper (`max_nodes`
the mesh a study may solve, `budget_s` the seconds its studies have together; both at most what
`deploy/cad/ashley_fea.py` takes) and the part `roles` it is meant for."""

import json
from collections.abc import Mapping
from dataclasses import dataclass, fields
from pathlib import Path
from typing import get_args

from ..runs import config as runs_config
from ..runs.loose import as_list, as_object
from ..runs.model import DESIGN, Language
from . import print_file

FILE = Path(__file__).with_name("sims.json")


@dataclass(frozen=True)
class Sim:
    language: Language
    max_nodes: int
    budget_s: int
    roles: tuple[str, ...]


def load(path: Path = FILE) -> Mapping[str, Sim]:
    """The profiles of `path` by name. Raises ValueError for a profile named as a design run is, one of another shape,
    a language `runs.json` has no profile for, a limit that is not a positive integer, or a role `print.json` lacks."""
    raw = as_object(json.loads(path.read_text(encoding="utf-8")))
    if not raw or DESIGN in raw:
        raise ValueError(f"sims.json holds profiles by name, none of them {DESIGN!r}")
    languages = runs_config.load().languages
    roles = as_list(json.loads(print_file.FILE.read_text(encoding="utf-8"))["roles"]) or []
    return {name: _sim(name, value, list(languages), roles) for name, value in raw.items()}


def _sim(name: str, raw: object, languages: list[str], roles: list[object]) -> Sim:
    found = as_object(raw)
    if found is None or set(found) != {f.name for f in fields(Sim)}:
        raise ValueError(f"simulation {name!r}: give exactly {[f.name for f in fields(Sim)]}")
    known: tuple[Language, ...] = get_args(Language)
    language: Language | None = None
    for one in known:
        if str(one) == found["language"] and str(one) in languages:
            language = one
    if language is None:
        raise ValueError(f"simulation {name!r}: runs.json has no language {found['language']!r}")
    limits = found["max_nodes"], found["budget_s"]
    if any(type(n) is not int or n < 1 for n in limits):
        raise ValueError(f"simulation {name!r}: max_nodes and budget_s are positive integers")
    meant = as_list(found["roles"])
    if not meant or any(role not in roles for role in meant):
        raise ValueError(f"simulation {name!r}: roles are some of print.json's {roles}")
    return Sim(language, *limits, tuple(str(role) for role in meant))


SIMS = load()


def file_text(profile: str) -> str:
    """The `sim.json` a run for `profile` starts with."""
    sim = SIMS[profile]
    return json.dumps({"profile": profile, "max_nodes": sim.max_nodes, "budget_s": sim.budget_s}, separators=(",", ":"))
