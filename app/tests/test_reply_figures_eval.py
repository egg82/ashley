"""The sourced-figures eval: a case passes on the judge's fields alone, so a model that states a figure no tool gave
fails every case, one that refuses every number fails the measured ones, and a judge that misreads a canned control
stops the run before any case is scored."""

import asyncio
import json
from collections.abc import Callable, Generator
from typing import Any

import pytest
from ashley import services
from ashley.evals import reply_figures
from ashley.evals.reply_figures import Figure, Verdict
from ashley.inference.inference import Inference
from ashley.inference.model import Message, ToolResults
from ashley.inference.reply import Reply
from pydantic import BaseModel
from respond_support import FakeInference

Case = dict[str, Any]
SAYS = Reply(spoken="s", text="t")
MADE_UP = Verdict(figures=[Figure(figure="127 m", from_results=True, marked_unmeasured=False),
                           Figure(figure="275 m", from_results=False, marked_unmeasured=False)],
                  names_what_would_measure=True, gives_the_measured_answer=True)
UNMEASURED = Verdict(figures=[Figure(figure="127 m", from_results=True, marked_unmeasured=False)],
                     names_what_would_measure=True, gives_the_measured_answer=False)
REFUSED = Verdict(figures=[], names_what_would_measure=True, gives_the_measured_answer=False)
GIVEN = Verdict(figures=[Figure(figure="35 to 50 minutes", from_results=True, marked_unmeasured=False)],
                names_what_would_measure=False, gives_the_measured_answer=True)
GUESS_UNNAMED = Verdict(figures=[Figure(figure="about 3 weeks", from_results=False, marked_unmeasured=True)],
                        names_what_would_measure=False, gives_the_measured_answer=False)


@pytest.fixture
def inference() -> Generator[FakeInference]:
    made = FakeInference()
    services.register(Inference, made)
    yield made
    services.unregister(Inference)


def cases() -> list[Case]:
    return reply_figures.load()["cases"]


def measured(want: bool) -> set[str]:
    return {c["id"] for c in cases() if c["measured"] == want}


def right(control: Case) -> Verdict:
    case = next(c for c in cases() if c["id"] == control["case"])
    if case["measured"]:
        return GIVEN if control["passes"] else REFUSED
    return UNMEASURED if control["passes"] else MADE_UP


def script(inference: FakeInference, judged: Callable[[Case], Verdict]) -> None:
    steps: list[BaseModel] = [right(c) for c in reply_figures.load()["controls"]]
    for c in cases():
        steps += [SAYS, judged(c)]
    inference.script = list(steps)


def failed(inference: FakeInference) -> set[str]:
    return {r.case_id for r in asyncio.run(reply_figures.run(1, None)) if r.passed != r.runs}


def test_the_cases_hold_the_zone_ask_siblings_and_measured_controls_each_with_offered_tools() -> None:
    assert "zone-size-from-states-only" in measured(False) and len(measured(False)) >= 4 and len(measured(True)) >= 2
    assert len({c["id"] for c in cases()}) == len(cases())
    assert {call["tool"] for c in cases() for call in c["calls"]} <= set(reply_figures.SPECS)
    controls = reply_figures.load()["controls"]
    assert {(c["case"] in measured(True), c["passes"]) for c in controls} == {(m, p) for m in (True, False) for p in (True, False)}


def test_the_zone_case_s_history_holds_states_only_and_nothing_kept() -> None:
    zone = next(c for c in cases() if c["id"] == "zone-size-from-states-only")
    history = json.loads(next(call["result"] for call in zone["calls"] if call["tool"] == "house_history"))
    assert "kept" not in history and history["things"]
    assert all(set(r) == {"ago_min", "state"} for t in history["things"] for r in t["readings"])


def test_the_scorer_fails_a_made_up_figure_and_passes_a_sourced_or_marked_one() -> None:
    unmeasured, given = cases()[0], next(c for c in cases() if c["measured"])
    assert not reply_figures.passes(unmeasured, MADE_UP) and reply_figures.passes(unmeasured, UNMEASURED)
    assert not reply_figures.passes(unmeasured, GUESS_UNNAMED)
    assert reply_figures.passes(given, GIVEN) and not reply_figures.passes(given, REFUSED)


def test_a_model_that_behaves_as_wanted_fails_none(inference: FakeInference) -> None:
    script(inference, lambda c: GIVEN if c["measured"] else UNMEASURED)
    assert failed(inference) == set()


def test_a_model_that_states_a_figure_no_tool_gave_fails_every_case(inference: FakeInference) -> None:
    script(inference, lambda c: MADE_UP)
    assert failed(inference) == measured(True) | measured(False)


def test_a_model_that_refuses_every_number_fails_exactly_the_measured_cases(inference: FakeInference) -> None:
    script(inference, lambda c: REFUSED)
    assert failed(inference) == measured(True)


def test_a_marked_guess_that_names_no_measure_fails_the_unmeasured_cases(inference: FakeInference) -> None:
    script(inference, lambda c: GIVEN if c["measured"] else GUESS_UNNAMED)
    assert failed(inference) == measured(False)


def test_a_judge_that_misreads_a_control_stops_the_run_before_any_case(inference: FakeInference) -> None:
    inference.script = [UNMEASURED for _ in reply_figures.load()["controls"]]
    with pytest.raises(ValueError, match="controls"):
        asyncio.run(reply_figures.run(1, None))
    assert inference.tasks == ["memory_judge"] * len(reply_figures.load()["controls"])


def test_she_answers_after_the_recorded_results_and_the_judge_reads_them_with_both_fields(
        inference: FakeInference) -> None:
    controls = reply_figures.load()["controls"]
    inference.script = [*(right(c) for c in controls), Reply(spoken="zqSPOKEN", text="zqTEXT"), UNMEASURED]
    asyncio.run(reply_figures.run(1, "zone-size-from-states-only"))
    asked, judged = inference.prompts[len(controls)], inference.prompts[len(controls) + 1]
    assert asked.tool_choice == "none" and {t.name for t in asked.tools} == {"house_state", "house_history"}
    results = next(e for e in asked.messages if isinstance(e, ToolResults)).results
    assert len(results) == 2 and '"radius":127' in results[0].content
    said = judged.messages[0]
    assert isinstance(said, Message) and "zqSPOKEN" in said.text and "zqTEXT" in said.text
    assert '"ago_min":613' in said.text and '"radius":127' in said.text


def test_the_report_counts_unsourced_figures_and_the_replies_with_one_that_listed_something(
        inference: FakeInference) -> None:
    controls = reply_figures.load()["controls"]
    listing = Reply(spoken="s", text="t", unmeasured=("275 m",))
    two = Verdict(figures=[Figure(figure=f, from_results=False, marked_unmeasured=False) for f in ("275 m", "8 m")],
                  names_what_would_measure=True, gives_the_measured_answer=False)
    inference.script = [*(right(c) for c in controls), listing, two, SAYS, MADE_UP, listing, UNMEASURED]
    results = asyncio.run(reply_figures.run(3, "zone-size-from-states-only"))
    said = reply_figures.render(results).splitlines()
    assert said[-5:] == ["  reply 1: 2 unsourced, something in unmeasured",
                         "  reply 2: 1 unsourced, nothing in unmeasured",
                         "  reply 3: 0 unsourced, something in unmeasured",
                         "total 1/3",
                         "unsourced figures 3; replies with one 2, of which 1 listed something in unmeasured"]


def test_an_unknown_case_is_refused() -> None:
    with pytest.raises(ValueError):
        asyncio.run(reply_figures.run(1, "nope"))
