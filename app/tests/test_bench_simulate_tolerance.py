"""A tolerance fit (`workshop.sims`, the profile `tolerance`): the `tolerance` section of the report read strictly, the
app's verdict on each check, her `bench_simulate` result saying every skip and shortfall, and the card's fit."""

import json
from dataclasses import replace
from typing import Any

import pytest

from ashley import services
from ashley.api.benches import detail_of
from ashley.workshop.commands import Add
from ashley.workshop.model import HER, Text
from ashley.workshop.tolerance_report import fit_of, judged
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import run
from test_bench_simulate import Bench, bench, card, reported

# What `ashley_tolerance` wrote in the CAD image: a sleeve on a shaft that binds at the largest one, a room for a guessed
# shaft that holds, a script reading no size, one with more corners than allowed and one with a corner that raises.
BINDS: dict[str, Any] = json.loads("""
{ "skip_reason": null, "detail": null, "varied": [{ "name": "shaft_d", "low": 9.8, "high": 10.2, "guessed": false}],
"exact": [], "unvaried": [], "corners": 2, "built": 2, "not_built": [], "not_built_total": 0, "over_time": [],
"over_time_total": 0, "checks": [{ "name": "parts_apart:sleeve:shaft", "rests_on": [ "shaft_form"], "middle": true,
"holds": false, "fails_at": [{ "shaft_d": 10.2}], "fails_total": 1, "absent_at": [], "absent_total": 0}]}
""")
GUESSED: dict[str, Any] = json.loads("""
{ "skip_reason": null, "detail": null, "varied": [{ "name": "shaft_d", "low": 9.8, "high": 10.2, "guessed": true}],
"exact": [], "unvaried": [], "corners": 2, "built": 2, "not_built": [], "not_built_total": 0, "over_time": [],
"over_time_total": 0, "checks": [{ "name": "room", "rests_on": [ "shaft_d"], "middle": true, "holds": true,
"fails_at": [], "fails_total": 0, "absent_at": [], "absent_total": 0}]}
""")
NOTHING: dict[str, Any] = json.loads("""
{ "skip_reason": "nothing_ranged", "detail": "no measurement with a tolerance was read through real()", "varied": [],
"exact": [], "unvaried": [], "corners": 0, "built": 0, "not_built": [], "not_built_total": 0, "over_time": [],
"over_time_total": 0, "checks": []}
""")
MANY: dict[str, Any] = json.loads("""
{ "skip_reason": "too_many_corners", "detail":
"2 ranged measurements (a, b) have 4 corners, over the 3 a fit may run here, so none was run", "varied": [{ "name":
"a", "low": 0.9, "high": 1.1, "guessed": false}, { "name": "b", "low": 1.8, "high": 2.2, "guessed": false}], "exact":
[], "unvaried": [], "corners": 4, "built": 0, "not_built": [], "not_built_total": 0, "over_time": [],
"over_time_total": 0, "checks": []}
""")
PARTIAL: dict[str, Any] = json.loads("""
{ "skip_reason": null, "detail": null, "varied": [{ "name": "a", "low": 0.9, "high": 1.1, "guessed": false}], "exact":
[], "unvaried": [], "corners": 2, "built": 1, "not_built": [{ "at": { "a": 1.1}, "error": "AssertionError: too big"}],
"not_built_total": 1, "over_time": [], "over_time_total": 0, "checks": [{ "name": "x", "rests_on": [ "a"], "middle":
true, "holds": false, "fails_at": [], "fails_total": 0, "absent_at": [], "absent_total": 0}]}
""")

ITEMS = [{"name": "shaft_d", "value": 10.0, "unit": "mm", "source": "bound", "tolerance": 0.2},
         {"kind": "choice", "name": "shaft_form", "label": "Shaft", "value": "round", "source": "guessed"}]
SURE = frozenset({"shaft_d", "shaft_form", "a"})


def fitted(section: dict[str, Any] | None) -> Any:
    """A finished run whose report holds `section` as its `tolerance` section, and a check that passes at the middle."""
    base = reported("fit")
    report = json.loads(base.files["out/report.json"])
    report.update({} if section is None else {"tolerance": section})
    return replace(base, files={"out/report.json": json.dumps(report)}, skipped=())


def altered(section: dict[str, Any], check: dict[str, Any], **top: object) -> dict[str, Any]:
    return {**section, **top, "checks": [{**section["checks"][0], **check}]}


@pytest.mark.parametrize("section", [BINDS, GUESSED, NOTHING, MANY, PARTIAL])
def test_the_real_section_is_read_whole(section: dict[str, Any]) -> None:
    found = fit_of(fitted(section))
    assert found is not None and found.model_dump(mode="json") == section


@pytest.mark.parametrize("section", [
    None,
    {**NOTHING, "extra": 1},
    {**NOTHING, "skip_reason": "tired"},
    {**NOTHING, "detail": None},
    {**NOTHING, "checks": BINDS["checks"]},
    {**BINDS, "detail": "d"},
    {k: v for k, v in BINDS.items() if k != "unvaried"},
    {**BINDS, "built": "2"},
    altered(BINDS, {"middle": "yes"}),
    altered(BINDS, {"fails_at": [{"shaft_d": "10.2"}]}),
])
def test_a_section_of_another_shape_or_none_is_unread(section: dict[str, Any] | None) -> None:
    assert fit_of(fitted(section)) is None


@pytest.mark.parametrize("change", [{"exit_code": 1}, {"outcome": "timed_out", "exit_code": None}, {"files": {}}])
def test_a_run_that_did_not_finish_has_no_fit_to_read(change: dict[str, Any]) -> None:
    assert fit_of(replace(fitted(BINDS), **change)) is None


HOLDS: dict[str, Any] = {"middle": True, "holds": True, "fails_at": [], "fails_total": 0}


@pytest.mark.parametrize("section, verdict", [
    (BINDS, "fail"),
    (altered(BINDS, {**HOLDS}), "pass"),
    (altered(BINDS, {**HOLDS, "middle": False}), "fail"),
    (altered(BINDS, {**HOLDS, "holds": False}), "unfinished"),
    (altered(BINDS, {**HOLDS, "middle": None}), "unfinished"),
    (altered(BINDS, {**HOLDS, "absent_total": 1}), "unfinished"),
    (altered(BINDS, {**HOLDS}, built=1), "unfinished"),
    (altered(BINDS, {**HOLDS}, unvaried=["b"]), "unfinished"),
    (altered(BINDS, {**HOLDS, "rests_on": ["elsewhere"]}), "unconfirmed"),
    (altered(BINDS, {**HOLDS, "rests_on": []}, varied=GUESSED["varied"]), "unconfirmed"),
    (GUESSED, "unconfirmed"),
    (PARTIAL, "unfinished"),
])
def test_the_apps_verdict_on_a_check(section: dict[str, Any], verdict: str) -> None:
    found = fit_of(fitted(section))
    assert found is not None
    assert [c.verdict for c in judged(found, SURE)] == [verdict]


async def simulated(b: Bench) -> dict[str, Any]:
    await b.designed()
    error, content = await b.simulate(profile="tolerance")
    assert not error, content
    return json.loads(content)


def answered(db_url: str, section: dict[str, Any] | None) -> dict[str, Any]:
    got: dict[str, Any] = {}

    async def scenario() -> None:
        async with bench(db_url, reported("fit"), fitted(section)) as b:
            got.update(await simulated(b))
            assert json.loads(b.box.jobs[1].files["sim.json"]) == {
                "profile": "tolerance", "max_corners": 32, "budget_s": 40}

    run(scenario())
    return got


def test_her_result_gives_the_fits_checks_and_never_the_middle_runs(db_url: str) -> None:
    got = answered(db_url, GUESSED)
    assert [(c["name"], c["verdict"]) for c in got["checks"]] == [("room", "unconfirmed")]
    assert got["fit"]["varied"] == GUESSED["varied"] and "checks" not in got["fit"]
    assert "no size between" in got["fit"]["looked_at"] and "note" not in got


@pytest.mark.parametrize("section, checks, note", [
    (NOTHING, [], "nothing was varied"),
    (MANY, [], "no combination of ends was run"),
    (PARTIAL, ["unfinished"], "not every combination"),
    ({**GUESSED, "checks": []}, [], "nothing was compared"),
    (None, None, "no readable result"),
])
def test_her_result_says_each_skip_and_shortfall(
        db_url: str, section: dict[str, Any] | None, checks: list[str] | None, note: str) -> None:
    got = answered(db_url, section)
    assert note in got["note"]
    assert (None if got["checks"] is None else [c["verdict"] for c in got["checks"]]) == checks


def test_nothing_ranged_is_said_without_naming_the_script_call(db_url: str) -> None:
    assert "real(" not in json.dumps(answered(db_url, NOTHING))


def test_the_card_carries_the_fit_with_units_and_verdicts(db_url: str) -> None:
    async def scenario() -> None:
        async with card(db_url, reported("fit"), fitted(BINDS)) as b:
            added = await services.get(Workshop).apply(
                b.owner, b.id, Add(HER, "facts", Text("m", json.dumps({"items": ITEMS})), "small"))
            assert added.outcome == "accepted"
            await simulated(b)
            (sim,) = (await detail_of(b.owner, b.id, b"k")).pieces[0].simulations
            found = sim.model_dump(mode="json")
            assert found["profile"] == "tolerance" and found["fit"] == {
                "ranges": [{"name": "shaft_d", "low": 9.8, "high": 10.2, "unit": "mm", "guessed": False}],
                "unvaried": [], "corners": 2, "built": 2, "not_built_total": 0, "over_time_total": 0,
                "fit_checks": [{"check": "parts_apart:sleeve:shaft", "fit_verdict": "fail", "fails_middle": False,
                                "fails_at": [[{"name": "shaft_d", "at_value": 10.2, "unit": "mm"}]], "fails_total": 1}]}

    run(scenario())


@pytest.mark.parametrize("section, fit", [
    (MANY, {"skip_reason": "too_many_corners", "corners": 4, "ranges": [
        {"name": "a", "low": 0.9, "high": 1.1, "unit": "", "guessed": False},
        {"name": "b", "low": 1.8, "high": 2.2, "unit": "", "guessed": False}]}),
    (None, None),
])
def test_the_card_says_a_skipped_or_unread_fit(db_url: str, section: dict[str, Any] | None, fit: object) -> None:
    async def scenario() -> None:
        async with card(db_url, reported("fit"), fitted(section)) as b:
            await simulated(b)
            (sim,) = (await detail_of(b.owner, b.id, b"k")).pieces[0].simulations
            assert sim.model_dump(mode="json", include={"profile", "fit"}) == {"profile": "tolerance", "fit": fit}

    run(scenario())
