"""Wire models for what a circuit run reports (`RunOutput.circuit`): the readout `ashley_circuit` wrote, with the app's
verdict (`ashley.workshop.circuit_report`)."""

from pydantic import BaseModel

from ..workshop.board_report import BoardNotDone, BoardReadout, Check
from ..workshop.circuit_report import CircuitReadout, NotDone
from ..workshop.rule_counts import ErcRule


class CircuitErcRule(BaseModel):
    """KiCad's rules check (electrical, or a board's) found `rule` `count` times at `severity` (`error`, `warning` or `exclusion`);
    `found_on` names the first few things it found it on, as KiCad describes them."""

    rule: str
    severity: str
    count: int
    found_on: list[str]


class CircuitBomLine(BaseModel):
    """Parts alike in value, footprint and symbol (`part`, `Library:Symbol`), by reference."""

    references: list[str]
    value: str
    footprint: str
    part: str
    quantity: int


class CircuitSpice(BaseModel):
    """The SPICE values asked for after `analysis`, by name as `numbers`; `failed` names each that did not come back and
    why; `units` holds the unit the script gave a value, by name; `skip_reason` is `unmodelled_parts` (naming them in `unmodelled`) when nothing was simulated."""

    analysis: str
    numbers: dict[str, float]
    failed: dict[str, str]
    skip_reason: str | None
    unmodelled: list[str]
    errors: list[str]
    units: dict[str, str]


class CircuitRuleCheck(BaseModel):
    """What one of KiCad's checks of a board found: every rule `broken`, warnings included, with the totals by severity.
    `not_run` are the rules KiCad ignored."""

    error_count: int
    warning_count: int
    broken: list[CircuitErcRule]
    not_run: list[str]


class CircuitMinimum(BaseModel):
    """The minimum `rule` (KiCad's name for it) was checked at `used_mm`, below KiCad's own default of `default_mm`."""

    rule: str
    used_mm: float
    default_mm: float


class CircuitBoard(BaseModel):
    """The two-layer board a circuit run laid out. Null is not known, never 0. It passed only when `board_not_done` is
    empty; otherwise that names what stopped it, `unfinished` with the image's word in `stopped_by` and why in
    `stopped_detail`. `design_rules` is KiCad's design rules check, `parity` its comparison with the schematic,
    `unrouted` the connections with no track, and `schematic_only` and `board_only` count the nets one side joins and the
    other does not, of `joined_nets`. `minimums` are the ones checked against, in mm; `lowered` names each below KiCad's
    own default and is null when that is not known. A pass holds only for a fab that can make the lowered ones."""

    board_not_done: list[BoardNotDone]
    width_mm: float
    height_mm: float
    copper_layers: int
    track_mm: float
    stopped_by: str | None
    stopped_detail: str | None
    minimums: dict[str, float] | None
    lowered: list[CircuitMinimum] | None
    design_rules: CircuitRuleCheck | None
    parity: CircuitRuleCheck | None
    unrouted: int | None
    joined_nets: int | None
    schematic_only: int | None
    board_only: int | None


class RunCircuit(BaseModel):
    """A circuit run's readout. `done` only when the ERC found no error, the drawn schematic joins exactly the pins the
    script joined, every SPICE value asked for came back, and the `board`, null when the run asked for none, has an
    empty `board_not_done`; `not_done` says which did not. `only_in_script` and
    `only_in_schematic` count the nets one side has that the other lacks, of `nets`. `ignored` are the ERC rules not run.
    Field names differ from the readout's own where the wire already gives that name another type."""

    name: str
    done: bool
    not_done: list[NotDone]
    erc_errors: int
    erc_warnings: int
    erc_rules: list[CircuitErcRule]
    ignored: list[str]
    nets: int
    only_in_script: int
    only_in_schematic: int
    bom: list[CircuitBomLine]
    spice: CircuitSpice | None
    board: CircuitBoard | None


def _rule_of_wire(rule: ErcRule) -> CircuitErcRule:
    return CircuitErcRule(rule=rule.rule, severity=rule.severity, count=rule.count, found_on=list(rule.items))


def _check_of_wire(check: Check | None) -> CircuitRuleCheck | None:
    return None if check is None else CircuitRuleCheck(
        error_count=check.errors, warning_count=check.warnings, broken=[_rule_of_wire(r) for r in check.rules],
        not_run=list(check.ignored))


def _board_of_wire(board: BoardReadout) -> CircuitBoard:
    return CircuitBoard(
        board_not_done=list(board.not_done), width_mm=board.width, height_mm=board.height, copper_layers=board.layers,
        track_mm=board.track, stopped_by=board.reason, stopped_detail=board.detail,
        minimums=None if board.minimums is None else dict(board.minimums),
        lowered=None if board.lowered is None else [
            CircuitMinimum(rule=m.rule, used_mm=m.used, default_mm=m.default) for m in board.lowered],
        design_rules=_check_of_wire(board.drc), parity=_check_of_wire(board.parity), unrouted=board.unrouted,
        joined_nets=board.nets, schematic_only=board.only_in_schematic, board_only=board.only_in_board)


def circuit_of_wire(found: CircuitReadout) -> RunCircuit:
    spice = found.spice
    return RunCircuit(
        name=found.name, done=found.done, not_done=list(found.not_done), erc_errors=found.erc_errors,
        erc_warnings=found.erc_warnings, ignored=list(found.ignored), nets=found.nets,
        only_in_script=found.only_in_script, only_in_schematic=found.only_in_schematic,
        erc_rules=[_rule_of_wire(r) for r in found.rules],
        board=None if found.board is None else _board_of_wire(found.board),
        bom=[CircuitBomLine(references=list(b.references), value=b.value, footprint=b.footprint, part=b.part,
                            quantity=b.quantity) for b in found.bom],
        spice=None if spice is None else CircuitSpice(analysis=spice.analysis, numbers=dict(spice.values),
                                                       failed=dict(spice.failed), skip_reason=spice.skipped,
                                                       unmodelled=list(spice.unmodelled), errors=list(spice.errors),
                                                       units=dict(spice.units)))
