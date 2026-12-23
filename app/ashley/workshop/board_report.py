"""The `board` section of a circuit readout (`circuit_report`): the two-layer board a script asked for, as
`ashley_circuit._board` (deploy/circuit/) laid it out and KiCad checked it, with the app's verdict. What the image did
not find out is None here, never 0.

KiCad's own default minimums are data (`board_minimums.json`), read out of the pinned image that file names. The readout
says only the minimums the check used, which the script may have lowered, so the app names each one below its default. A
readout from another KiCad version is not compared: its defaults are not known here."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .automation_config import object_of
from .rule_counts import ErcRule, count_of, number, rules_of, strings, total

BoardNotDone = Literal["unfinished", "drc_errors", "parity_errors", "unrouted", "connectivity"]
Joined = tuple[int, int, int]
_KEPT = json.loads(Path(__file__).with_name("board_minimums.json").read_text())
KICAD: str = _KEPT["kicad"]
DEFAULTS: Mapping[str, float] = _KEPT["minimums"]
"""KiCad `KICAD`'s Board Setup minimums on a new board, in mm, by their name in the project file."""
_NM = 1e6
"""KiCad holds lengths in whole nanometres, so two minimums are the same when they round to the same one."""


@dataclass(frozen=True)
class Check:
    """What one of KiCad's checks found, in the terms of the electrical one."""

    errors: int
    warnings: int
    rules: tuple[ErcRule, ...]
    ignored: tuple[str, ...]


@dataclass(frozen=True)
class Lowered:
    """The minimum `rule` was checked at `used` mm, below KiCad's own default of `default` mm."""

    rule: str
    used: float
    default: float


@dataclass(frozen=True)
class BoardReadout:
    """The board of a run that asked for one. `not_done` is empty only when it was routed whole and checked (`reason` is
    None; otherwise the image's word for what stopped it, `detail` for a person), KiCad's design rules (`drc`) and its
    comparison with the schematic (`parity`) found no error, no connection is `unrouted`, and board and schematic join
    the same pads (`only_in_schematic` and `only_in_board` count the nets one has and the other lacks, of `nets`).
    `minimums` are the ones checked against, in mm, and `lowered` those below KiCad's defaults: a pass holds only for a
    fab that can make them. None is not known."""

    width: float
    height: float
    layers: int
    track: float
    reason: str | None
    detail: str | None
    minimums: Mapping[str, float] | None
    lowered: tuple[Lowered, ...] | None
    drc: Check | None
    parity: Check | None
    unrouted: int | None
    nets: int | None
    only_in_schematic: int | None
    only_in_board: int | None
    not_done: tuple[BoardNotDone, ...]


class _Misshapen(Exception):
    """The section is not of the shape the helper writes."""


def board_of(value: object) -> BoardReadout | None:
    """The readout's `board` section; None when it is not of the shape the helper writes: a total that disagrees with its
    rules, a minimum missing, or a count left null by a board said to be finished."""
    try:
        return _board(_object(value))
    except _Misshapen:
        return None


def _board(raw: dict[str, object]) -> BoardReadout:
    width, height, track = _length(raw.get("width")), _length(raw.get("height")), _length(raw.get("track"))
    reason, detail = _text(raw, "reason"), _text(raw, "detail")
    drc, parity = _check(_given(raw, "drc")), _check(_given(raw, "parity"))
    unrouted = None if _given(raw, "unrouted") is None else _count(raw["unrouted"])
    minimums, joined = _minimums(_given(raw, "minimums")), _joined(_given(raw, "connectivity"))
    if reason is None and (drc is None or parity is None or unrouted is None or minimums is None or joined is None):
        raise _Misshapen
    nets, schematic, board = joined or (None, None, None)
    return BoardReadout(width, height, _count(raw.get("layers")), track, reason, detail, minimums,
                        _lowered(minimums, _object(raw.get("tools")).get("kicad")), drc, parity, unrouted, nets,
                        schematic, board, _verdict(reason, drc, parity, unrouted, joined))


def _verdict(reason: str | None, drc: Check | None, parity: Check | None, unrouted: int | None,
             joined: Joined | None) -> tuple[BoardNotDone, ...]:
    failed: dict[BoardNotDone, bool] = {
        "unfinished": reason is not None,
        "drc_errors": drc is not None and drc.errors > 0,
        "parity_errors": parity is not None and parity.errors > 0,
        "unrouted": unrouted is not None and unrouted > 0,
        "connectivity": joined is not None and (joined[1] > 0 or joined[2] > 0)}
    return tuple(name for name, so in failed.items() if so)


def _lowered(minimums: Mapping[str, float] | None, kicad: object) -> tuple[Lowered, ...] | None:
    if not isinstance(kicad, str):
        raise _Misshapen
    if minimums is None or kicad != KICAD:
        return None
    if set(minimums) != set(DEFAULTS):
        raise _Misshapen
    return tuple(Lowered(rule, minimums[rule], default) for rule, default in DEFAULTS.items()
                 if round(minimums[rule] * _NM) < round(default * _NM))


def _given(raw: dict[str, object], key: str) -> object:
    """`raw[key]`, which the helper always writes: a null is not known, a missing key is another shape."""
    if key not in raw:
        raise _Misshapen
    return raw[key]


def _object(value: object) -> dict[str, object]:
    found = object_of(value)
    if found is None:
        raise _Misshapen
    return found


def _text(raw: dict[str, object], key: str) -> str | None:
    value = _given(raw, key)
    if value is not None and not isinstance(value, str):
        raise _Misshapen
    return value


def _count(value: object) -> int:
    found = count_of(value)
    if found is None:
        raise _Misshapen
    return found


def _length(value: object) -> float:
    found = number(value)
    if found is None:
        raise _Misshapen
    return found


def _check(value: object) -> Check | None:
    if value is None:
        return None
    raw = _object(value)
    errors, warnings = _count(raw.get("errors")), _count(raw.get("warnings"))
    rules, ignored = rules_of(raw.get("rules")), strings(raw.get("ignored"))
    if rules is None or ignored is None or errors != total(rules, "error") or warnings != total(rules, "warning"):
        raise _Misshapen
    return Check(errors, warnings, rules, ignored)


def _minimums(value: object) -> dict[str, float] | None:
    return None if value is None else {rule: _length(n) for rule, n in _object(value).items()}


def _joined(value: object) -> Joined | None:
    if value is None:
        return None
    raw = _object(value)
    return _count(raw.get("nets")), _count(raw.get("only_in_schematic")), _count(raw.get("only_in_board"))
