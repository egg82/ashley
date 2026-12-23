"""The parts of a circuit readout its sections share (`circuit_report`, `board_report`), each read strictly: None for a
value that is not of the shape `ashley_circuit` writes, never a stand-in."""

import math
from dataclasses import dataclass
from typing import Any

from .automation_config import object_of

SEVERITIES = ("error", "warning", "exclusion")


@dataclass(frozen=True)
class ErcRule:
    """KiCad's ERC found `rule` (its key, `power_pin_not_driven`) `count` times at `severity`; `items` names the first
    few things it found it on, as KiCad describes them."""

    rule: str
    severity: str
    count: int
    items: tuple[str, ...]


def list_of(value: object) -> list[object] | None:
    loose: Any = value
    return list[object](loose) if isinstance(value, list) else None


def number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def count_of(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def strings(value: object) -> tuple[str, ...] | None:
    found = list_of(value)
    if found is None or not all(isinstance(v, str) for v in found):
        return None
    return tuple(str(v) for v in found)


def total(rules: tuple[ErcRule, ...], severity: str) -> int:
    return sum(r.count for r in rules if r.severity == severity)


def rules_of(value: object) -> tuple[ErcRule, ...] | None:
    found = list_of(value)
    if found is None:
        return None
    made: list[ErcRule] = []
    for raw in found:
        fields = object_of(raw)
        if fields is None:
            return None
        rule, severity, count, items = fields.get("rule"), fields.get("severity"), count_of(fields.get("count")), strings(fields.get("items"))
        if not isinstance(rule, str) or severity not in SEVERITIES or count is None or items is None:
            return None
        made.append(ErcRule(rule, str(severity), count, items))
    return tuple(made)
