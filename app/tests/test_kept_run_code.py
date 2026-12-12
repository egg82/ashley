"""`run_code`'s `inputs` (`ashley.tools.run_inputs`), end to end through the Kubernetes sandbox: a kept file named by its
handle reaches the run as `inputs/<n>.jsonl` in the tar its init container reads, and the result names the paths; a
handle that cannot be honoured, too many inputs, or more bytes than the profile takes is an error naming why, and no
run is recorded and no pod made. Logs carry the count, never a handle."""

import asyncio
import io
import json
from dataclasses import replace
from pathlib import Path

import pytest
from ashley import services
from ashley.files.memory import MemoryStore
from ashley.inference.model import ToolCall, ToolResult
from ashley.runs import unpack
from ashley.runs.runs import Runs
from ashley.tools import kept, run_inputs
from ashley.tools.run_code import INSTRUCTIONS, NAME, RunCodeTools, spec
from kept_support import HOME, Attached, Book, logged, sandbox, wired
from sandbox_support import CONFIG, PYTHON, FakeKube

RUNS = replace(CONFIG, languages={"python": replace(PYTHON, input_bytes=4096)})
FIRST: list[kept.Record] = [{"id": "device_tracker.phone", "state": "work", "attributes": {"latitude": 1.5, "gps_accuracy": 8}}]
SECOND: list[kept.Record] = [{"id": "sensor.rack", "state": str(n)} for n in range(3)]


@pytest.fixture
def world(tmp_path: Path) -> tuple[MemoryStore, Book, FakeKube, Attached]:
    store, book = wired(), Book()
    services.register(Runs, book)
    fake, api = sandbox(tmp_path, RUNS)
    return store, book, fake, api


def handle(records: list[kept.Record], outside: bool = False, household: int = HOME) -> str:
    got = asyncio.run(kept.keep(household, records, outside))
    assert got is not None
    return str(got["kept"])


def call(inputs: object) -> ToolResult:
    tools = RunCodeTools(HOME, 20, 30, RUNS)
    return asyncio.run(tools.call(ToolCall("c1", NAME, {"language": "python", "script": "print(1)", "inputs": inputs})))


def test_kept_files_reach_the_run_in_order_through_the_init_containers_tar(world: tuple[MemoryStore, Book, FakeKube, Attached],
                                                                         tmp_path: Path) -> None:
    _, book, fake, api = world
    got = call([handle(FIRST), handle(SECOND)])
    assert not got.is_error, got.content
    assert json.loads(got.content)["inputs"] == ["inputs/1.jsonl", "inputs/2.jsonl"] and got.outside is None
    (run,) = book.started
    assert set(run.inputs) == {"1.jsonl", "2.jsonl"} and all(f.kept and f.household_id == HOME for f in run.inputs.values())
    assert fake.created[0]["spec"]["initContainers"]
    unpack.unpack(io.BytesIO(api.sent), {n: (f.size, f.sha256) for n, f in run.inputs.items()}, tmp_path)
    assert [json.loads(line) for line in (tmp_path / "1.jsonl").read_text().splitlines()] == [kept.flat(r) for r in FIRST]
    assert [json.loads(line)["state"] for line in (tmp_path / "2.jsonl").read_text().splitlines()] == ["0", "1", "2"]


def test_a_run_without_inputs_names_none(world: tuple[MemoryStore, Book, FakeKube, Attached]) -> None:
    _, book, fake, _ = world
    got = call([])
    assert not got.is_error and "inputs" not in json.loads(got.content)
    assert book.started[0].inputs == {} and "initContainers" not in fake.created[0]["spec"]


def test_a_run_over_an_outside_kept_file_is_tainted(world: tuple[MemoryStore, Book, FakeKube, Attached]) -> None:
    got = call([handle(SECOND), handle(FIRST, outside=True)])
    assert not got.is_error and got.outside is True and got.taints(False)


def refused(got: ToolResult, world: tuple[MemoryStore, Book, FakeKube, Attached], start: str) -> None:
    _, book, fake, _ = world
    assert got.is_error and got.content.startswith(start), got.content
    assert book.started == [] and fake.created == []


def test_a_forged_expired_or_other_households_handle_names_its_place_and_runs_nothing(
        world: tuple[MemoryStore, Book, FakeKube, Attached]) -> None:
    good = handle(FIRST)
    got = call([good, good[:-2] + "xx"])
    refused(got, world, "bad_input")
    assert "inputs[1]" in got.content and run_inputs.HINTS["invalid"] in got.content and good not in got.content
    got = call([handle(FIRST, household=HOME + 1)])
    refused(got, world, "bad_input")
    assert "inputs[0]" in got.content and run_inputs.HINTS["not_yours"] in got.content


def test_a_handle_whose_file_is_gone_or_a_store_that_is_down_runs_nothing(
        world: tuple[MemoryStore, Book, FakeKube, Attached]) -> None:
    store = world[0]
    good = handle(FIRST)
    store.objects.clear()
    got = call([good])
    refused(got, world, "bad_input")
    assert run_inputs.HINTS["gone"] in got.content
    store.down = True
    refused(call([good]), world, "unavailable")


@pytest.mark.parametrize("inputs", [["h"] * (run_inputs.MAX_INPUTS + 1), "one", [3], [""]])
def test_inputs_off_their_schema_are_bad_arguments(world: tuple[MemoryStore, Book, FakeKube, Attached],
                                                   inputs: object) -> None:
    refused(call(inputs), world, "bad_arguments")


def test_the_most_inputs_run_and_one_more_does_not(world: tuple[MemoryStore, Book, FakeKube, Attached]) -> None:
    good = handle(SECOND)
    assert not call([good] * run_inputs.MAX_INPUTS).is_error
    assert run_inputs.MAX_INPUTS == 4


def test_inputs_together_over_the_profiles_bytes_run_nothing(world: tuple[MemoryStore, Book, FakeKube, Attached]) -> None:
    big = handle([{"n": n, "pad": "x" * 100} for n in range(30)])
    size = len(world[0].objects[next(iter(world[0].objects))])
    assert size < 4096 < 2 * size
    got = call([big, big])
    refused(got, world, "bad_input")
    assert "4096" in got.content


def test_the_call_logs_the_input_count_and_no_handle(world: tuple[MemoryStore, Book, FakeKube, Attached],
                                                     caplog: pytest.LogCaptureFixture) -> None:
    good = handle(FIRST)
    with caplog.at_level("INFO"):
        call([good])
        call([good + "x"])
    lines = [getattr(r, "fields") for r in caplog.records if r.getMessage() == "tools.call"]
    assert [(f["outcome"], f.get("inputs"), f.get("why")) for f in lines] == [("ok", 1, None), ("bad_input", None, "invalid")]
    assert good not in logged(caplog) and good.split(".")[1] not in logged(caplog)


def test_she_is_told_each_inputs_path_before_the_first_run(world: tuple[MemoryStore, Book, FakeKube, Attached]) -> None:
    told = json.dumps(spec(("python",)).parameters) + INSTRUCTIONS
    mounted = json.loads(call([handle(FIRST), handle(SECOND)]).content)["inputs"]
    assert mounted == ["inputs/1.jsonl", "inputs/2.jsonl"] and all(path in told for path in mounted)
