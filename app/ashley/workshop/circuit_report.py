"""What a circuit run reports: the `out/report.json` that `ashley_circuit.finish` writes in the circuit image
(deploy/circuit/), read into a `CircuitReadout` whose verdict is computed here from its counts. The script records what
KiCad, the netlist comparison and ngspice said; it never says done."""

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from ..runs.model import Output
from .automation_config import object_of
from .model_report import REPORT

NotDone = Literal["erc_errors", "connectivity", "spice"]
VERDICTS: tuple[NotDone, ...] = ("erc_errors", "connectivity", "spice")
SEVERITIES = ("error", "warning", "exclusion")


@dataclass(frozen=True)
class ErcRule:
    """KiCad's ERC found `rule` (its key, `power_pin_not_driven`) `count` times at `severity`; `items` names the first
    few things it found it on, as KiCad describes them."""

    rule: str
    severity: str
    count: int
    items: tuple[str, ...]


@dataclass(frozen=True)
class BomLine:
    """Parts alike in value, footprint and symbol (`part`, `Library:Symbol`), by reference."""

    references: tuple[str, ...]
    value: str
    footprint: str
    part: str
    quantity: int


@dataclass(frozen=True)
class SpiceResult:
    """The SPICE values asked for after `analysis`: each that came back as one finite number, each that did not with
    why (`no_value`, `not_one_number`), the unit the script gave each in `units`, and `skipped` (`unmodelled_parts`, naming them) when nothing was simulated
    because the schematic holds parts with no model. `errors` are ngspice's first error lines."""

    analysis: str
    values: Mapping[str, float]
    failed: Mapping[str, str]
    skipped: str | None
    unmodelled: tuple[str, ...]
    errors: tuple[str, ...]
    units: Mapping[str, str]


@dataclass(frozen=True)
class CircuitReadout:
    """A circuit run's readout. `done` only when KiCad's ERC found no error, the drawn schematic joins exactly the pins
    the script joined (`only_in_script` and `only_in_schematic` count the nets one has and the other lacks, of `nets`),
    and every SPICE value asked for came back; `not_done` says which failed. Warnings never stop it."""

    name: str
    erc_errors: int
    erc_warnings: int
    rules: tuple[ErcRule, ...]
    ignored: tuple[str, ...]
    nets: int
    only_in_script: int
    only_in_schematic: int
    bom: tuple[BomLine, ...]
    spice: SpiceResult | None
    files: Mapping[str, object] = field(default_factory=dict[str, object])
    not_done: tuple[NotDone, ...] = ()

    @property
    def done(self) -> bool:
        return not self.not_done


def readout_of(output: Output) -> CircuitReadout | None:
    """The readout a run that ran to its end with exit 0 left in `out/report.json`; None when there is no such run or
    file, or the file is not of the shape `ashley_circuit.finish` writes (its totals disagreeing with its rules included)."""
    text = output.files.get(REPORT)
    if output.outcome != "ran" or output.exit_code != 0 or text is None:
        return None
    try:
        raw = object_of(json.loads(text))
    except ValueError:
        return None
    if raw is None or raw.get("kind") != "circuit":
        return None
    return _readout(raw)


def _readout(raw: dict[str, object]) -> CircuitReadout | None:
    erc, joined, files = object_of(raw.get("erc")), object_of(raw.get("connectivity")), object_of(raw.get("files"))
    name, bom = raw.get("name"), _list(raw.get("bom"))
    if erc is None or joined is None or files is None or not isinstance(name, str) or bom is None:
        return None
    rules, ignored = _rules(erc.get("rules")), _strings(erc.get("ignored"))
    errors, warnings = _count(erc.get("errors")), _count(erc.get("warnings"))
    nets, script, drawn = (_count(joined.get(k)) for k in ("nets", "only_in_script", "only_in_schematic"))
    lines = [_bom_line(b) for b in bom]
    spice = None if raw.get("spice") is None else _spice(raw.get("spice"))
    good_lines = [b for b in lines if b is not None]
    if (rules is None or ignored is None or errors is None or warnings is None or nets is None or script is None
            or drawn is None or len(good_lines) != len(lines) or spice is False):
        return None
    if errors != _total(rules, "error") or warnings != _total(rules, "warning"):
        return None
    not_done: list[NotDone] = []
    if errors:
        not_done.append("erc_errors")
    if script or drawn:
        not_done.append("connectivity")
    if spice is not None and (spice.failed or spice.skipped):
        not_done.append("spice")
    return CircuitReadout(name, errors, warnings, rules, ignored, nets, script, drawn, tuple(good_lines), spice,
                          files, tuple(not_done))


def _list(value: object) -> list[object] | None:
    loose: Any = value
    return list[object](loose) if isinstance(value, list) else None


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def _count(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _strings(value: object) -> tuple[str, ...] | None:
    found = _list(value)
    if found is None or not all(isinstance(v, str) for v in found):
        return None
    return tuple(str(v) for v in found)


def _total(rules: tuple[ErcRule, ...], severity: str) -> int:
    return sum(r.count for r in rules if r.severity == severity)


def _rules(value: object) -> tuple[ErcRule, ...] | None:
    found = _list(value)
    if found is None:
        return None
    made: list[ErcRule] = []
    for raw in found:
        fields = object_of(raw)
        if fields is None:
            return None
        rule, severity, count, items = fields.get("rule"), fields.get("severity"), _count(fields.get("count")), _strings(fields.get("items"))
        if not isinstance(rule, str) or severity not in SEVERITIES or count is None or items is None:
            return None
        made.append(ErcRule(rule, str(severity), count, items))
    return tuple(made)


def _bom_line(raw: object) -> BomLine | None:
    fields = object_of(raw)
    if fields is None:
        return None
    refs, quantity = _strings(fields.get("references")), _count(fields.get("quantity"))
    value, footprint, part = fields.get("value"), fields.get("footprint"), fields.get("part")
    if refs is None or quantity is None or not all(isinstance(s, str) for s in (value, footprint, part)):
        return None
    return BomLine(refs, str(value), str(footprint), str(part), quantity)


def _spice(raw: object) -> SpiceResult | Literal[False]:
    """The `spice` section, or False when it is not of the shape the helper writes."""
    fields = object_of(raw)
    values = None if fields is None else object_of(fields.get("values"))
    failed = None if fields is None else object_of(fields.get("failed"))
    units = None if fields is None else object_of(fields.get("units", {}))
    if fields is None or values is None or failed is None or units is None:
        return False
    analysis, skipped = fields.get("analysis"), fields.get("skipped")
    unmodelled, errors = _strings(fields.get("unmodelled")), _strings(fields.get("errors"))
    numbers = {k: n for k, n in ((k, _number(v)) for k, v in values.items()) if n is not None}
    if (not isinstance(analysis, str) or skipped not in (None, "unmodelled_parts") or unmodelled is None
            or errors is None or len(numbers) != len(values) or not all(isinstance(v, str) for v in (*failed.values(), *units.values()))):
        return False
    return SpiceResult(analysis, numbers,
                       {k: str(v) for k, v in failed.items()}, None if skipped is None else str(skipped), unmodelled, errors,
                       {k: str(v) for k, v in units.items()})
