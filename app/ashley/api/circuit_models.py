"""Wire models for what a circuit run reports (`RunOutput.circuit`): the readout `ashley_circuit` wrote, with the app's
verdict (`ashley.workshop.circuit_report`)."""

from typing import Literal

from pydantic import BaseModel

from ..workshop.circuit_report import CircuitReadout


class CircuitErcRule(BaseModel):
    """KiCad's electrical rules check found `rule` `count` times at `severity` (`error`, `warning` or `exclusion`);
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


class RunCircuit(BaseModel):
    """A circuit run's readout. `done` only when the ERC found no error, the drawn schematic joins exactly the pins the
    script joined, and every SPICE value asked for came back; `not_done` says which did not. `only_in_script` and
    `only_in_schematic` count the nets one side has that the other lacks, of `nets`. `ignored` are the ERC rules not run.
    Field names differ from the readout's own where the wire already gives that name another type."""

    name: str
    done: bool
    not_done: list[Literal["erc_errors", "connectivity", "spice"]]
    erc_errors: int
    erc_warnings: int
    erc_rules: list[CircuitErcRule]
    ignored: list[str]
    nets: int
    only_in_script: int
    only_in_schematic: int
    bom: list[CircuitBomLine]
    spice: CircuitSpice | None


def circuit_of_wire(found: CircuitReadout) -> RunCircuit:
    spice = found.spice
    return RunCircuit(
        name=found.name, done=found.done, not_done=list(found.not_done), erc_errors=found.erc_errors,
        erc_warnings=found.erc_warnings, ignored=list(found.ignored), nets=found.nets,
        only_in_script=found.only_in_script, only_in_schematic=found.only_in_schematic,
        erc_rules=[CircuitErcRule(rule=r.rule, severity=r.severity, count=r.count, found_on=list(r.items))
                   for r in found.rules],
        bom=[CircuitBomLine(references=list(b.references), value=b.value, footprint=b.footprint, part=b.part,
                            quantity=b.quantity) for b in found.bom],
        spice=None if spice is None else CircuitSpice(analysis=spice.analysis, numbers=dict(spice.values),
                                                       failed=dict(spice.failed), skip_reason=spice.skipped,
                                                       unmodelled=list(spice.unmodelled), errors=list(spice.errors),
                                                       units=dict(spice.units)))
