"""`printing_slice` through `PrintSliceTools` and the Bambuddy adapter, against a fake Bambuddy whose bodies are the ones
its source builds (`SlicerPipelineResponse`, the slice route's 202, `GET /slice-jobs/{id}`): a saved slicer pipeline's
presets start the slice, a finished one gives the sliced file with its print time and filament, a slow one answers that it
is still going, and no slicer, no saved setup, a refusal and a failure are each their own outcome."""

import asyncio
import json
from collections.abc import Iterator
from dataclasses import replace

import pytest
from ashley import services
from ashley.bambuddy.client import Bambuddy
from ashley.bambuddy.printing import BambuddyPrinting
from ashley.connections.connections import Connections
from ashley.inference.model import ToolCall, ToolResult
from ashley.printing.printing import Printing
from ashley.tools import printing_config
from ashley.tools.printing_queue_specs import SLICE
from ashley.tools.printing_slice import PrintSliceTools
from bambuddy_support import FakeBambuddy, held, pipeline, slice_job, sliced

HOME = 10
CONFIG = replace(printing_config.load(), slice_wait_s=0.2, slice_poll_s=0.01)


@pytest.fixture
def fake() -> Iterator[FakeBambuddy]:
    found = FakeBambuddy()
    services.register(Connections, held(HOME))
    services.register(Bambuddy, found.client())
    services.register(Printing, BambuddyPrinting())
    yield found


def said(household: int = HOME, **arguments: object) -> ToolResult:
    async def go() -> ToolResult:
        return await PrintSliceTools(household, CONFIG).call(ToolCall("c", SLICE, arguments))
    return asyncio.run(go())


def outcome(result: ToolResult) -> str:
    return result.content.split(":", 1)[0] if result.is_error else json.loads(result.content)["outcome"]


@pytest.mark.changes("printing_slice")
def test_the_only_saved_setup_slices_and_the_answer_is_the_sliced_file(fake: FakeBambuddy) -> None:
    fake.jobs = [slice_job("running"), sliced()]
    got = said(file_id="2")
    assert json.loads(got.content) == {"outcome": "sliced", "file_id": "9", "print_seconds": 1427, "grams": 8.94}
    assert got.changed
    assert fake.slices == [(2, {
        "printer_preset": {"source": "standard", "id": "Bambu Lab X1 Carbon 0.4 nozzle"},
        "process_preset": {"source": "standard", "id": "0.20mm Standard @BBL X1C"},
        "filament_presets": [{"source": "local", "id": "3"}], "bed_type": "Textured PEI Plate"})]


@pytest.mark.parametrize("zero", [True, False])
def test_a_time_or_weight_the_slicer_did_not_report_is_unknown(fake: FakeBambuddy, zero: bool) -> None:
    done = sliced(0, 0.0)
    if not zero:
        done["result"] = {"library_file_id": 9}
    fake.jobs = [done]
    body = json.loads(said(file_id="2").content)
    assert (body["print_seconds"], body["grams"]) == ("unknown", "unknown")


def test_a_slice_past_the_wait_is_still_going_and_is_read_by_its_job_without_starting_another(fake: FakeBambuddy) -> None:
    fake.jobs = [slice_job("running")]
    got = said(file_id="2")
    assert json.loads(got.content) == {"outcome": "slicing", "file_id": "2", "job_id": "1"}
    assert got.changed
    fake.jobs = [sliced()]
    again = said(file_id="2", job_id="1")
    assert (outcome(again), again.changed, len(fake.slices)) == ("sliced", False, 1)


def test_several_setups_are_listed_and_the_named_one_is_used(fake: FakeBambuddy) -> None:
    fake.answers["/api/v1/slicer-pipelines/"] = {"pipelines": [pipeline(4, "PLA 0.20"), pipeline(5, "PETG", None)]}
    got = said(file_id="2")
    assert json.loads(got.content) == {"outcome": "choose_setup", "setups": [
        {"id": "4", "name": "PLA 0.20", "printer_model": "X1C"}, {"id": "5", "name": "PETG"}]}
    assert (got.changed, fake.slices) == (False, [])
    assert outcome(said(file_id="2", setup="5", plate=2)) == "sliced"
    assert fake.slices[0][1]["plate"] == 2
    assert outcome(said(file_id="2", setup="6")) == "not_found"


def test_no_slicer_and_no_saved_setup_are_said_apart_and_start_nothing(fake: FakeBambuddy) -> None:
    fake.answers["/api/v1/slicer-pipelines/"] = {"pipelines": []}
    assert outcome(said(file_id="2")) == "no_setup"
    fake.answers["/api/v1/settings/"] = {"use_slicer_api": False}
    assert outcome(said(file_id="2")) == "not_set_up"
    assert fake.slices == []


@pytest.mark.parametrize(("status", "want"), [(400, "rejected"), (403, "refused"), (504, "timed_out"),
                                              (502, "failed"), (500, "failed")])
def test_a_failed_job_says_what_kind_of_failure(fake: FakeBambuddy, status: int, want: str) -> None:
    fake.jobs = [slice_job("failed", error_status=status, error_detail="stand.stl does not fit")]
    got = said(file_id="2")
    assert outcome(got) == want
    assert ".stl" not in got.content


def test_a_job_bambuddy_forgot_or_gave_to_another_file_is_gone(fake: FakeBambuddy) -> None:
    fake.jobs = []
    assert outcome(said(file_id="2", job_id="1")) == "gone"
    fake.jobs = [slice_job("completed", source=3)]
    assert outcome(said(file_id="2", job_id="1")) == "gone"


def test_what_bambuddy_turns_away_at_the_start_is_typed(fake: FakeBambuddy) -> None:
    assert outcome(said(file_id="77")) == "not_found"
    fake.unsliceable = {2}
    assert outcome(said(file_id="2")) == "rejected"
    fake.forbidden = {"/api/v1/library/files/2/slice"}
    assert outcome(said(file_id="2")) == "refused"
    assert outcome(said(HOME + 1, file_id="2")) == "not_connected"
    assert outcome(said(file_id="x")) == "bad_arguments"


def test_it_is_judged_returns_no_outside_text_and_is_offered_only_with_a_manager(fake: FakeBambuddy) -> None:
    async def specs(household: int) -> tuple[object, ...]:
        offered = (await PrintSliceTools(household, CONFIG).catalogue()).specs
        return tuple((s.name, s.reads, s.outside, s.tier) for s in offered)

    assert asyncio.run(specs(HOME)) == ((SLICE, False, False, "judged"),)
    assert asyncio.run(specs(HOME + 1)) == ()
