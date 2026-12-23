"""The board a circuit run laid out (`ashley.workshop.board_report`), judged by the app. The readouts were captured from
the circuit image (deploy/circuit/), by the scripts of its own `test_ashley_board.py`: a board that passed, one whose
pads short, one left unrouted, the ESP32 board that passes only with a lowered minimum, and one with no room."""

import json
from pathlib import Path
from typing import Any

import pytest
from ashley.api.circuit_models import circuit_of_wire
from ashley.runs.model import Output
from ashley.workshop.board_report import DEFAULTS, KICAD, BoardReadout, Lowered
from ashley.workshop.circuit_report import CircuitReadout, readout_of

APP = Path(__file__).resolve().parents[1]
CAPTURED = Path(__file__).parent / "circuit_readouts"
HOLE = Lowered("min_through_hole_diameter", 0.2, 0.3)
CONFLICT: dict[str, object] = {"errors": 1, "warnings": 0, "ignored": ["missing_courtyard"], "rules": [
    {"rule": "net_conflict", "severity": "error", "count": 1, "items": ["Pad 1 of R1"]}]}


def captured(name: str) -> dict[str, Any]:
    return json.loads((CAPTURED / f"{name}.json").read_text())


def readout(report: object) -> CircuitReadout | None:
    return readout_of(Output("ran", 0, "", "", files={"out/report.json": json.dumps(report)}))


def judged(report: object) -> tuple[CircuitReadout, BoardReadout]:
    found = readout(report)
    assert found is not None and found.board is not None
    return found, found.board


def test_a_board_routed_whole_and_checked_clean_is_done() -> None:
    found, board = judged(captured("board_passed"))
    assert found.done and board.not_done == () and board.lowered == ()
    assert board.drc is not None and board.parity is not None
    assert (board.unrouted, board.drc.errors, board.parity.errors) == (0, 0, 0)


def test_a_design_rule_error_is_not_done_though_the_schematic_is_clean() -> None:
    found, board = judged(captured("board_errors"))
    assert found.erc_errors == 0 and found.not_done == ("board",) and board.not_done == ("drc_errors",)
    assert board.drc is not None and board.drc.errors == 3


def test_a_connection_left_unrouted_is_not_done() -> None:
    found, board = judged(captured("board_unrouted"))
    assert found.not_done == ("board",) and board.not_done == ("unfinished", "unrouted") and board.unrouted == 1


def test_a_board_never_laid_out_is_not_done_and_its_counts_are_not_known() -> None:
    found, board = judged(captured("board_no_room"))
    assert found.not_done == ("board",) and board.not_done == ("unfinished",) and board.reason == "no_room"
    unknown: tuple[object, ...] = (board.drc, board.parity, board.unrouted, board.nets, board.only_in_schematic, board.only_in_board, board.minimums, board.lowered)
    assert all(v is None for v in unknown)
    wire = circuit_of_wire(found).board
    assert wire is not None
    shown: tuple[object, ...] = (wire.design_rules, wire.parity, wire.unrouted, wire.schematic_only, wire.board_only, wire.lowered)
    assert all(v is None for v in shown)


@pytest.mark.parametrize(("section", "value", "why"), [
    ("reason", "export_failed", "unfinished"),
    ("reason", "a reason this app does not know", "unfinished"),
    ("parity", CONFLICT, "parity_errors"),
    ("unrouted", 2, "unrouted"),
    ("connectivity", {"nets": 4, "only_in_schematic": 1, "only_in_board": 0}, "connectivity"),
    ("connectivity", {"nets": 4, "only_in_schematic": 0, "only_in_board": 1}, "connectivity"),
])
def test_each_thing_that_stops_a_board_stops_it_alone(section: str, value: object, why: str) -> None:
    report = captured("board_passed")
    report["board"][section] = value
    found, board = judged(report)
    assert not found.done and found.not_done == ("board",) and board.not_done == (why,)


def test_a_minimum_below_kicads_default_is_named_with_both_numbers_on_a_board_that_passed() -> None:
    found, board = judged(captured("board_lowered"))
    assert found.done and board.lowered == (HOLE,)
    wire = circuit_of_wire(found).board
    assert wire is not None and wire.lowered is not None
    assert [m.model_dump() for m in wire.lowered] == [
        {"rule": "min_through_hole_diameter", "used_mm": 0.2, "default_mm": 0.3}]


@pytest.mark.parametrize("rule", [rule for rule, default in DEFAULTS.items() if default > 0])
def test_every_minimum_is_compared_and_one_raised_or_equal_is_not_named(rule: str) -> None:
    report = captured("board_passed")
    default = DEFAULTS[rule]
    report["board"]["minimums"][rule] = default - 0.000001
    assert [m.rule for m in judged(report)[1].lowered or ()] == [rule]
    for same_or_higher in (default + 1e-12, default - 1e-12, default * 2):
        report["board"]["minimums"][rule] = same_or_higher
        assert judged(report)[1].lowered == ()


def test_the_defaults_are_what_the_image_checks_a_board_against_when_the_script_sets_none() -> None:
    assert captured("board_passed")["board"]["minimums"] == DEFAULTS
    assert captured("board_passed")["board"]["tools"]["kicad"] == KICAD


def test_the_defaults_were_read_from_the_image_the_circuit_image_is_built_on() -> None:
    """A moved KiCad pin fails here until board_minimums.json is read again from the new image, as its `read_from` says."""
    kept = json.loads((APP / "ashley" / "workshop" / "board_minimums.json").read_text())
    lines = (APP.parent / "deploy" / "circuit" / "Containerfile").read_text().splitlines()
    stages = [line.split()[1] for line in lines if line.startswith("FROM ")]
    assert stages and set(stages) == {kept["image"]}


def test_against_another_kicad_the_lowered_minimums_are_not_known_rather_than_none() -> None:
    report = captured("board_lowered")
    report["board"]["tools"]["kicad"] = "11.0.0"
    found, board = judged(report)
    assert board.lowered is None and board.minimums is not None
    wire = circuit_of_wire(found).board
    assert wire is not None and wire.lowered is None and wire.minimums is not None


@pytest.mark.parametrize(("path", "value"), [
    ((), None), ((), []), ((), {}),
    (("drc", "errors"), 0),
    (("drc", "warnings"), 0),
    (("drc", "rules", 0, "count"), "1"),
    (("drc",), None),
    (("parity",), None),
    (("parity", "warnings"), 0),
    (("unrouted",), None),
    (("unrouted",), -1),
    (("unrouted",), False),
    (("connectivity",), None),
    (("connectivity", "only_in_board"), None),
    (("minimums",), None),
    (("minimums", "min_clearance"), None),
    (("minimums",), {"min_clearance": 0.0}),
    (("width",), "20"),
    (("reason",), 3),
    (("tools",), {}),
])
def test_a_finished_board_not_of_the_helpers_shape_is_no_readout(path: tuple[str | int, ...], value: object) -> None:
    report = captured("board_errors")
    target: Any = report
    keys = ("board", *path)
    for key in keys[:-1]:
        target = target[key]
    assert target[keys[-1]] is not value
    target[keys[-1]] = value
    assert readout(report) is None


@pytest.mark.parametrize("key", ["reason", "detail", "drc", "parity", "unrouted", "connectivity", "minimums", "tools"])
def test_a_key_left_out_is_no_readout_even_where_a_null_would_be_one(key: str) -> None:
    report = captured("board_no_room")
    assert readout(report) is not None
    del report["board"][key]
    assert readout(report) is None


@pytest.mark.parametrize(("name", "not_done"), [
    ("esp32_board", ()), ("divider_undriven", ("erc_errors",)), ("divider_spice", ("spice",))])
def test_a_run_that_asked_for_no_board_is_judged_on_its_schematic_alone(name: str, not_done: tuple[str, ...]) -> None:
    report = captured(name)
    assert "board" not in report
    found = readout(report)
    assert found is not None and found.board is None and found.not_done == not_done
    assert found.judged == ("erc_errors", "connectivity", "spice") and circuit_of_wire(found).board is None


def test_the_web_clients_circuit_samples_are_what_the_wire_says_of_the_captured_readouts() -> None:
    samples = json.loads((APP / "web" / "harness" / "pieces" / "circuits.json").read_text())
    names = {"no_board": "esp32_board", **{n: f"board_{n}" for n in ("passed", "errors", "unrouted", "lowered", "no_room")}}
    assert set(samples) == set(names)
    for sample, name in names.items():
        found = readout(captured(name))
        assert found is not None and samples[sample] == circuit_of_wire(found).model_dump()
