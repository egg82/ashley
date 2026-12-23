"""A motion simulation (`workshop.sims`, the profile `motion`): the `motion` section of the report read strictly, her
`bench_simulate` result saying only the steps were looked at, the design run's readout naming an unasked motion, the
limits each profile has within the CAD image's, and the card's motions as shares of the way through."""

import ast
import json
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

import pytest

from ashley.api.benches import detail_of
from ashley.inference.model import ToolCall
from ashley.workshop import sims
from ashley.workshop.motion_report import motions_of
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import run
from test_bench_simulate import SOLVED, UNASKED, bench, card, reported

CAD = Path(__file__).resolve().parents[2] / "deploy" / "cad"

# What `ashley_motion` wrote in the CAD image for a flap swung into a post, a block slid clear and one over the steps.
REAL: dict[str, Any] = json.loads("""
{"motions": [{"name": "open", "parts": ["flap"], "skip_reason": null, "steps": 18, "span": [0.0, 1.0],
"largest_step_mm": 3.50362, "largest_step_deg": 10.0, "overlaps": [{"a": "flap", "b": "post",
"first": 0.4444444444444444, "volume_mm3": 31.999999999999996, "last": 0.5555555555555556, "at": 0.5,
"drawn_volume_mm3": 0.0}], "clearance": {"a": "flap", "b": "block", "mm": 18.0, "at": 0.0},
"clearance_skipped": null, "seconds": 0.07}, {"name": "away", "parts": ["block"], "skip_reason": null, "steps": 4,
"span": [0.0, 8.0], "largest_step_mm": 2.0, "largest_step_deg": 0.0, "overlaps": [], "clearance": {"a": "flap",
"b": "block", "mm": 18.0, "at": 0.0}, "clearance_skipped": null, "seconds": 0.0}, {"name": "fine", "parts": ["flap"],
"skip_reason": "too_many_steps", "detail": "2000 steps are over the 1440 a motion may take here"}]}
""")
HIT, CLEAR, OVER = REAL["motions"]

# And for a lid turned shut in degrees past a post, a block slid clear, a drawer drawn into its rail, and a tray whose
# gap to a holed plate the budget did not reach.
TURNED: list[dict[str, Any]] = json.loads("""
[{"name": "close", "parts": ["lid"], "skip_reason": null, "steps": 18, "span": [180.0, 0.0],
"largest_step_mm": 3.50362, "largest_step_deg": 10.0, "overlaps": [{"a": "lid", "b": "post", "first": 100.0,
"volume_mm3": 31.999999999999996, "last": 80.0, "at": 90.0, "drawn_volume_mm3": 0.0}], "clearance": {"a": "lid",
"b": "drawer", "mm": 18.0, "at": 0.0}, "clearance_skipped": null, "seconds": 0.09}, {"name": "slide",
"parts": ["drawer"], "skip_reason": null, "steps": 8, "span": [20.0, 40.0], "largest_step_mm": 2.5,
"largest_step_deg": 0.0, "overlaps": [], "clearance": {"a": "drawer", "b": "rail", "mm": 8.0, "at": 20.0},
"clearance_skipped": null, "seconds": 0.01}, {"name": "pull", "parts": ["drawer"], "skip_reason": null, "steps": 8,
"span": [0.0, 16.0], "largest_step_mm": 2.0, "largest_step_deg": 0.0, "overlaps": [{"a": "drawer", "b": "rail",
"first": 0.0, "volume_mm3": 7.999999999999998, "last": 10.0, "at": 0.0, "drawn_volume_mm3": 7.999999999999998}],
"clearance": {"a": "lid", "b": "drawer", "mm": 18.0, "at": 0.0}, "clearance_skipped": null, "seconds": 0.05},
{"name": "lift", "parts": ["tray"], "skip_reason": null, "steps": 200, "span": [30.0, 0.0], "largest_step_mm": 0.15,
"largest_step_deg": 0.0, "overlaps": [], "clearance": null, "clearance_skipped": "over_time", "seconds": 5.83}]
""")
NOT_ASKED = {"name": "open", "parts": ["flap"], "skip_reason": "not_asked", "detail": "d"}


def moved(motions: list[dict[str, Any]] | None, **other: object) -> Any:
    """A finished run whose report holds `motions` as its `motion` section and `other` sections."""
    base = reported("moving")
    report = json.loads(base.files["out/report.json"])
    report.update(other, **({} if motions is None else {"motion": {"motions": motions}}))
    return replace(base, files={"out/report.json": json.dumps(report)}, skipped=())


def test_the_real_section_is_read_whole() -> None:
    found = motions_of(moved(REAL["motions"]))
    assert found is not None
    assert [m.model_dump(mode="json") for m in found] == REAL["motions"]
    assert motions_of(moved(None)) == ()


@pytest.mark.parametrize("entry", [
    {**OVER, "overlaps": []},
    {**CLEAR, "detail": "d"},
    {**CLEAR, "largest_step_mm": None},
    {k: v for k, v in CLEAR.items() if k != "largest_step_mm"},
    {**CLEAR, "clearance_skipped": "not_looked"},
    {**HIT, "overlaps": [{**HIT["overlaps"][0], "extra": 1}]},
    {**CLEAR, "clearance": {**CLEAR["clearance"], "mm": "18"}},
    {**OVER, "skip_reason": ""},
])
def test_a_motion_is_solved_or_skipped_and_one_of_another_shape_is_unread(entry: dict[str, Any]) -> None:
    assert motions_of(moved([HIT, entry])) is None


@pytest.mark.parametrize("change", [{"exit_code": 1}, {"outcome": "timed_out", "exit_code": None}, {"files": {}}])
def test_a_run_that_did_not_finish_has_no_motions_to_read(change: dict[str, Any]) -> None:
    assert motions_of(replace(moved(REAL["motions"]), **change)) is None


def test_a_motion_simulation_answers_with_each_motion_and_says_only_the_steps_were_looked_at(db_url: str) -> None:
    async def scenario() -> None:
        async with bench(db_url, reported("moving"), moved(REAL["motions"])) as b:
            await b.designed()
            error, content = await b.simulate(profile="motion")
            assert not error, content
            got = json.loads(content)
            assert got["profile"] == "motion" and "studies" not in got and "note" not in got
            hit, clear, over = got["motions"]
            assert "19 positions" in hit["looked_at"] and "3.50362 mm" in hit["looked_at"]
            assert "10 degrees" in hit["looked_at"] and "5 positions" in clear["looked_at"]
            assert {k: v for k, v in hit.items() if k != "looked_at"} == HIT
            assert over == OVER
            assert json.loads(b.box.jobs[1].files["sim.json"]) == {"profile": "motion", "max_steps": 1440, "budget_s": 40}

    run(scenario())


@pytest.mark.parametrize("motions, note, read", [
    (None, "declared no motion", []), ([{**CLEAR, "detail": "d"}], "no readable motion", None)])
def test_a_motion_simulation_with_nothing_to_read_says_which(
        db_url: str, motions: list[dict[str, Any]] | None, note: str, read: list[object] | None) -> None:
    async def scenario() -> None:
        async with bench(db_url, reported("moving"), moved(motions)) as b:
            await b.designed()
            got = json.loads((await b.simulate(profile="motion"))[1])
            assert got["motions"] == read and note in got["note"]

    run(scenario())


@pytest.mark.parametrize("roles, runs", [
    (("enclosure",), True), (("fit",), True), (("moving", "structural"), True),
    (("structural", "flexure"), False), (("decorative", "reference"), False),
])
def test_motion_is_for_parts_that_can_move(db_url: str, roles: tuple[str, ...], runs: bool) -> None:
    async def scenario() -> None:
        async with bench(db_url, reported(*roles)) as b:
            await b.designed()
            error, content = await b.simulate(profile="motion")
            assert (not error, len(b.box.jobs)) == (runs, 2 if runs else 1), content
            assert runs or content.startswith("mismatch:")

    run(scenario())


@pytest.mark.parametrize("motions, studies, said", [
    ([NOT_ASKED], None, ["the motion open (profile motion)"]),
    ([NOT_ASKED], [UNASKED], ["the motion open (profile motion)", "a study of arm (profile fea)"]),
    ([CLEAR, OVER], [SOLVED], []),
])
def test_a_design_runs_readout_names_a_declared_motion_that_was_not_asked_for(
        db_url: str, motions: list[dict[str, Any]], studies: list[dict[str, Any]] | None, said: list[str]) -> None:
    async def scenario() -> None:
        other = {} if studies is None else {"fea": {"studies": studies}}
        async with bench(db_url, moved(motions, **other)) as b:
            got = json.loads((await b.tools().call(ToolCall(
                "r", "bench_run", {"piece_id": 1, "base_version": 1, "language": "build123d"}))).content)
            assert ("simulation" in got) is bool(said)
            assert all(words in got["simulation"] for words in said)

    run(scenario())


def image_number(module: str, name: str) -> int:
    """The number the CAD image's `module` assigns to `name`."""
    tree = ast.parse((CAD / f"{module}.py").read_text(encoding="utf-8"))
    (value,) = [ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                and [getattr(t, "id", None) for t in node.targets] == [name]]
    return int(value)


def test_no_profile_asks_more_than_the_image_takes() -> None:
    budget = image_number("ashley_fea", "MAX_BUDGET_S")
    ceilings = {"fea": {"max_nodes": image_number("ashley_fea", "MAX_NODES"), "budget_s": budget},
                "motion": {"max_steps": image_number("ashley_motion", "MAX_STEPS"), "budget_s": budget},
                "tolerance": {"max_corners": image_number("ashley_tolerance", "MAX_CORNERS"), "budget_s": budget}}
    assert set(sims.SIMS) == set(ceilings)
    for name, sim in sims.SIMS.items():
        asked = asdict(sim.limits)
        assert set(asked) == set(ceilings[name])
        assert all(1 <= asked[key] <= most for key, most in ceilings[name].items()), name


@pytest.mark.parametrize("name, change", [
    ("motion", {"max_steps": 0}), ("motion", {"max_nodes": 5}), ("motion", {"budget_s": True}), ("cfd", {}),
])
def test_each_profile_has_its_own_limits_and_no_others(tmp_path: Path, name: str, change: dict[str, object]) -> None:
    path = tmp_path / "sims.json"
    good = json.loads(sims.FILE.read_text(encoding="utf-8"))["motion"]
    path.write_text(json.dumps({name: {**good, **change}}), encoding="utf-8")
    with pytest.raises(ValueError):
        sims.load(path)


def test_the_card_carries_the_motion_run_beside_the_fea_one(db_url: str) -> None:
    async def scenario() -> None:
        outputs = (reported("moving"), moved([*TURNED, OVER]), reported("moving", studies=[SOLVED]))
        async with card(db_url, *outputs) as b:
            await b.designed()
            assert not (await b.simulate(profile="motion"))[0]
            assert not (await b.simulate())[0]
            sims = (await detail_of(b.owner, b.id, b"k")).pieces[0].simulations
            found = {s.profile: s.model_dump(mode="json") for s in sims}
            assert set(found) == {"fea", "motion"} and len(found["fea"]["studies"]) == 1
            close, slide, pull, lift, over = found["motion"]["motions"]
            assert close == {"motion": "close", "gap": {"a": "lid", "b": "drawer", "gap_mm": 18.0, "at_share": 1.0},
                             "hits": [{"a": "lid", "b": "post", "from_share": pytest.approx(4 / 9),
                                       "to_share": pytest.approx(5 / 9), "as_drawn": False}]}
            assert slide == {"motion": "slide", "hits": [],
                             "gap": {"a": "drawer", "b": "rail", "gap_mm": 8.0, "at_share": 0.0}}
            assert pull["hits"] == [{"a": "drawer", "b": "rail", "from_share": 0.0, "to_share": 0.625, "as_drawn": True}]
            assert lift == {"motion": "lift", "hits": [], "gap": None}
            assert over == {"motion": "fine", "skip_reason": "too_many_steps", "detail": OVER["detail"]}

    run(scenario())


def test_the_card_says_a_motion_run_it_cannot_read_has_no_motions(db_url: str) -> None:
    async def scenario() -> None:
        async with card(db_url, reported("moving"), moved([{**CLEAR, "detail": "d"}])) as b:
            await b.designed()
            await b.simulate(profile="motion")
            (sim,) = (await detail_of(b.owner, b.id, b"k")).pieces[0].simulations
            assert sim.model_dump(include={"profile", "motions"}) == {"profile": "motion", "motions": None}

    run(scenario())
