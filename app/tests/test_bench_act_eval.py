"""The bench-act eval's scripted mode (`python -m ashley.evals bench-act --scripted`): every case passes with the fixes in
place, and the cases that a setting can undo fail without it, so the grading is able to fail."""

import asyncio
from collections.abc import Generator

import pytest
from ashley import services
from ashley.evals import bench_act
from ashley.evals.bench_act import Options
from ashley.evals.bench_act_fakes import Clock, Clocked, Recorded
from ashley.evals.bench_act_policy import Scripted
from ashley.evals.house_guard import RecordingInference
from ashley.inference.model import ToolCall
from ashley.inference.inference import Inference
from ashley.tools import bench_capture


@pytest.fixture(autouse=True)
def unwired() -> Generator[None]:
    yield
    services.unregister(Inference)
    bench_capture.uninstall()


def run(case: str | None = None, options: Options = Options(scripted=True)) -> list[bench_act.Result]:
    return asyncio.run(bench_act.run(1, case, options))


def test_every_case_passes_with_the_fixes_in_place() -> None:
    results = run()
    assert len(results) >= 9 and [r.case_id for r in results if not r.passed] == []


@pytest.mark.parametrize("case, options", [
    ("E4", Options(scripted=True, clock="age", windows=0)),
    ("E5", Options(scripted=True, windows=0)),
    ("E6", Options(scripted=True, now=False)),
    ("E7", Options(scripted=True, now=False, hold=6)),
    ("E8", Options(scripted=True, now=False)),
])
def test_a_case_fails_when_the_fix_it_measures_is_taken_away(case: str, options: Options) -> None:
    assert [r.passed for r in run(case, options)] == [False]


def test_a_model_away_for_one_run_fails_that_run_and_the_rest_are_still_measured() -> None:
    services.register(Inference, Clocked(Scripted("talker"), Clock(), 0, fail_at=1))
    results = asyncio.run(bench_act.run(2, "E7", Options()))
    assert [r.passed for r in results] == [False, True] and results[0].metrics == {"unavailable": True}


def test_an_unknown_case_is_refused() -> None:
    with pytest.raises(ValueError):
        run("E99")


def test_a_live_run_is_not_asked_for_a_window_it_may_rightly_not_need() -> None:
    e5 = next(c for c in bench_act.load() if c["id"] == "E5")
    assert "windows_taken" not in e5["expect"] and e5["expect_scripted"] == {"windows_taken": 1}
    assert run("E5", Options(scripted=True, windows=0))[0].passed is False


def test_a_held_turn_that_moved_resumes_on_the_bench_it_moved_to() -> None:
    assert [r.passed for r in run("E6")] == [True]
    clocked = services.get(Inference)
    assert isinstance(clocked, Clocked) and isinstance(clocked.inner, RecordingInference)
    scripted = clocked.inner.inner
    assert isinstance(scripted, Scripted)
    offered = [{t.name for t in p.tools} for p in scripted.seen]
    assert len(offered) == 3 and "bench_read" not in offered[0] and all("bench_read" in o for o in offered[1:])


def test_a_bench_show_is_a_view_and_no_change() -> None:
    capture = bench_capture.load(bench_act.CAPTURE)
    bench_capture.install(capture)
    source = Recorded(bench_act.bench_source(capture), capture)
    got = asyncio.run(source.call(ToolCall("s", "bench_show", {"all": True})))
    assert not got.is_error and source.changes == [] and source.calls_named("bench_show") == 1


def test_a_chat_ask_to_add_to_an_open_bench_passes_only_when_pieces_land_or_she_says_she_could_not_reach_it() -> None:
    assert [r.passed for r in run("E9")] == [True]
    assert run("E9")[0].metrics["pieces_added"] == 1
    assert [r.passed for r in run("E9", Options(scripted=True, now=False))] == [False]
    unreached: dict[str, object] = {"pieces_added": 0, "owed": "workshop"}
    assert bench_act.passes({"added_or_owed": True}, unreached) is True
    assert bench_act.passes({"added_or_owed": True}, {**unreached, "owed": None}) is False
