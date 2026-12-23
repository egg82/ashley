"""What a circuit run reports (`ashley.workshop.circuit_report`): the `out/report.json` that `ashley_circuit.finish` writes,
read into a readout whose verdict the app computes from the counts. The readouts here were captured from the circuit
image (`deploy/circuit/test_ashley_circuit.py`'s circuits): a divider whose ground nothing drives, the ESP32 board, and
the divider with SPICE values asked for."""

import json
from pathlib import Path
from typing import Any

import pytest
from ashley.runs.model import Outcome, Output
from ashley.workshop.circuit_report import CircuitReadout, readout_of

CAPTURED = Path(__file__).parent / "circuit_readouts"


def captured(name: str) -> dict[str, Any]:
    return json.loads((CAPTURED / name).read_text())


def ran(report: object, outcome: Outcome = "ran", exit_code: int | None = 0) -> Output:
    return Output(outcome, exit_code, "", "", files={"out/report.json": json.dumps(report)})


def readout(report: object, **kw: Any) -> CircuitReadout | None:
    return readout_of(ran(report, **kw))


def test_a_clean_board_is_done() -> None:
    found = readout(captured("esp32_board.json"))
    assert found is not None and found.done and found.not_done == ()
    assert (found.erc_errors, found.only_in_script, found.only_in_schematic) == (0, 0, 0)
    assert sum(line.quantity for line in found.bom) == 7


def test_an_erc_error_is_never_done() -> None:
    found = readout(captured("divider_undriven.json"))
    assert found is not None and not found.done and found.not_done == ("erc_errors",)
    assert [(r.rule, r.severity, r.count) for r in found.rules if r.severity == "error"] == [
        ("power_pin_not_driven", "error", 1)]


def test_a_drawing_that_joins_other_pins_is_not_done() -> None:
    report = captured("esp32_board.json")
    report["connectivity"]["only_in_schematic"] = 1
    found = readout(report)
    assert found is not None and not found.done and found.not_done == ("connectivity",)


def test_a_spice_value_that_did_not_come_back_is_not_done_and_the_rest_are_numbers() -> None:
    found = readout(captured("divider_spice.json"))
    assert found is not None and found.spice is not None
    assert found.spice.values == {"out": pytest.approx(2.5)}
    assert dict(found.spice.failed) == {"nothing": "no_value"}
    assert not found.done and found.not_done == ("spice",)


def test_totals_that_disagree_with_the_rules_are_no_readout() -> None:
    report = captured("divider_undriven.json")
    report["erc"]["errors"] = 0
    assert readout(report) is None


@pytest.mark.parametrize(("path", "value"), [
    (("erc",), None),
    (("kind",), "model"),
    (("bom", 0, "quantity"), "2"),
    (("erc", "rules", 0, "count"), -1),
    (("connectivity", "nets"), True),
])
def test_a_report_not_of_the_helpers_shape_is_none(path: tuple[str | int, ...], value: object) -> None:
    report = captured("divider_undriven.json")
    target: Any = report
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    assert readout(report) is None


def test_a_non_finite_spice_value_is_no_readout() -> None:
    text = (CAPTURED / "divider_spice.json").read_text().replace('"out": 2.5', '"out": NaN')
    assert "NaN" in text
    assert readout_of(Output("ran", 0, "", "", files={"out/report.json": text})) is None


def test_only_a_run_that_ran_to_exit_zero_has_a_readout() -> None:
    report = captured("esp32_board.json")
    assert readout(report, exit_code=1) is None
    assert readout(report, outcome="timed_out", exit_code=None) is None
    assert readout_of(Output("ran", 0, "", "", files={})) is None


def test_a_value_keeps_the_unit_the_script_gave_it() -> None:
    report = captured("divider_spice.json")
    old = readout(report)
    report["spice"]["units"] = {"out": "V"}
    new = readout(report)
    assert old is not None and old.spice is not None and dict(old.spice.units) == {}
    assert new is not None and new.spice is not None and dict(new.spice.units) == {"out": "V"}
    report["spice"]["units"] = {"out": 3}
    assert readout(report) is None
