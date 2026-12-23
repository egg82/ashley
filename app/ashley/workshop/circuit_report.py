"""What a circuit run reports: the `out/report.json` that `ashley_circuit.finish` writes in the circuit image
(deploy/circuit/), read into a `CircuitReadout` whose verdict is computed here from its counts. The script records what
KiCad, the netlist comparison and ngspice said; it never says done. A run that asked for a board has its section too
(`board_report`)."""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

from ..runs.model import Output
from .automation_config import object_of
from .board_report import BoardReadout, board_of
from .model_report import REPORT
from .rule_counts import ErcRule, count_of, list_of, number, rules_of, strings, total

NotDone = Literal["erc_errors", "connectivity", "spice", "board"]
VERDICTS: tuple[NotDone, ...] = ("erc_errors", "connectivity", "spice")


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
    every SPICE value asked for came back, and the board, when the run asked for one (None otherwise), has nothing in its
    own `not_done`; `not_done` says which failed. Warnings never stop it."""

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
    board: BoardReadout | None = None
    files: Mapping[str, object] = field(default_factory=dict[str, object])
    not_done: tuple[NotDone, ...] = ()

    @property
    def done(self) -> bool:
        return not self.not_done

    @property
    def judged(self) -> tuple[NotDone, ...]:
        """The verdicts this run can fail: the board's only when it asked for one."""
        return VERDICTS if self.board is None else (*VERDICTS, "board")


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
    name, bom = raw.get("name"), list_of(raw.get("bom"))
    if erc is None or joined is None or files is None or not isinstance(name, str) or bom is None:
        return None
    rules, ignored = rules_of(erc.get("rules")), strings(erc.get("ignored"))
    errors, warnings = count_of(erc.get("errors")), count_of(erc.get("warnings"))
    nets, script, drawn = (count_of(joined.get(k)) for k in ("nets", "only_in_script", "only_in_schematic"))
    lines = [_bom_line(b) for b in bom]
    spice = None if raw.get("spice") is None else _spice(raw.get("spice"))
    board = board_of(raw["board"]) if "board" in raw else None
    good_lines = [b for b in lines if b is not None]
    if (rules is None or ignored is None or errors is None or warnings is None or nets is None or script is None
            or drawn is None or len(good_lines) != len(lines) or spice is False
            or ("board" in raw and board is None)):
        return None
    if errors != total(rules, "error") or warnings != total(rules, "warning"):
        return None
    not_done: list[NotDone] = []
    if errors:
        not_done.append("erc_errors")
    if script or drawn:
        not_done.append("connectivity")
    if spice is not None and (spice.failed or spice.skipped):
        not_done.append("spice")
    if board is not None and board.not_done:
        not_done.append("board")
    return CircuitReadout(name, errors, warnings, rules, ignored, nets, script, drawn, tuple(good_lines), spice,
                          board, files, tuple(not_done))


def _bom_line(raw: object) -> BomLine | None:
    fields = object_of(raw)
    if fields is None:
        return None
    refs, quantity = strings(fields.get("references")), count_of(fields.get("quantity"))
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
    unmodelled, errors = strings(fields.get("unmodelled")), strings(fields.get("errors"))
    numbers = {k: n for k, n in ((k, number(v)) for k, v in values.items()) if n is not None}
    if (not isinstance(analysis, str) or skipped not in (None, "unmodelled_parts") or unmodelled is None
            or errors is None or len(numbers) != len(values) or not all(isinstance(v, str) for v in (*failed.values(), *units.values()))):
        return False
    return SpiceResult(analysis, numbers,
                       {k: str(v) for k, v in failed.items()}, None if skipped is None else str(skipped), unmodelled, errors,
                       {k: str(v) for k, v in units.items()})
