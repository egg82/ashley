"""`house_history` keeps what its answer leaves out: a history's answer shows states only, in its full and its shortened
form, and both carry the handle and shape of a kept file holding every reading with the thing's attributes then; a
read that takes in a thing of an `outside_domains` domain keeps an outside file, and a run over it is tainted."""

import asyncio
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from ashley import services
from ashley.files.memory import MemoryStore
from ashley.home_assistant import irreversible
from ashley.home_assistant.house import Reading
from ashley.inference.model import ToolCall, ToolResult
from ashley.runs.runs import Runs
from ashley.tools import house_look_config, house_state_config
from ashley.tools.house_act import Rules
from ashley.tools.house_tools import HouseTools
from ashley.tools.run_code import NAME, RunCodeTools
from house_double_support import MemoryHouse, ago, state
from kept_support import HOME, Book, logged, sandbox, wired
from sandbox_support import CONFIG, PYTHON

LOOK = house_look_config.load()
STATE = house_state_config.load()
RUNS = replace(CONFIG, languages={"python": replace(PYTHON, input_bytes=65536)})
FIX = {"latitude": 40.1, "longitude": -105.2, "gps_accuracy": 8, "friendly_name": "Phone"}


def house() -> MemoryHouse:
    h = MemoryHouse(things=[state("device_tracker.phone", "Phone", "work"), state("light.hall", "Hall", "off", "Hall"),
                            state("calendar.home", "Home", "off")])
    h.readings = {"device_tracker.phone": [Reading(ago(90), "home", {"gps_accuracy": 30}), Reading(ago(5), "work", FIX)],
                  "light.hall": [Reading(ago(20), "on")],
                  "calendar.home": [Reading(ago(10), "on", {"message": "words someone else wrote"})]}
    return h


@pytest.fixture
def store() -> MemoryStore:
    return wired()


def read(*ids: str, look: house_look_config.HouseLookConfig = LOOK) -> dict[str, Any]:
    tools = HouseTools(house(), Rules((), (), irreversible.load()), look, STATE, "", HOME)
    got = asyncio.run(tools.call(ToolCall("h1", "house_history", {"ids": list(ids), "hours": 2})))
    assert not got.is_error, got.content
    loaded: dict[str, Any] = json.loads(got.content)
    return loaded


def kept_rows(store: MemoryStore) -> list[dict[str, Any]]:
    ((_, data),) = store.objects.items()
    return [json.loads(line) for line in data.decode().splitlines()]


def test_a_history_answer_shows_states_and_keeps_every_reading_with_its_attributes(store: MemoryStore) -> None:
    got = read("device_tracker.phone", "light.hall")
    assert got["rows"] == 3 and isinstance(got["kept"], str)
    assert {"attributes.latitude", "attributes.gps_accuracy", "id", "at", "state"} <= set(got["fields"])
    assert all(set(r) == {"ago_min", "state"} for t in got["things"] for r in t["readings"])
    assert "40.1" not in json.dumps(got["things"])
    rows = kept_rows(store)
    assert [(r["id"], r["state"]) for r in rows] == [("device_tracker.phone", "home"), ("device_tracker.phone", "work"),
                                                     ("light.hall", "on")]
    assert {k: rows[1][f"attributes.{k}"] for k in FIX} == FIX and set(rows[2]) == {"id", "at", "state"}
    assert set(rows[0]) == {"id", "at", "state", "attributes.gps_accuracy"}


def test_the_shortened_answer_stays_counts_only_and_still_says_kept(store: MemoryStore) -> None:
    got = read("device_tracker.phone", "light.hall", look=replace(LOOK, max_chars=1))
    assert got["narrow_by"] == ["hours", "ids"] and got["complete"] is False
    assert got["things"] == [{"id": "device_tracker.phone", "changes": 2}, {"id": "light.hall", "changes": 1}]
    assert got["rows"] == 3 and isinstance(got["kept"], str) and "attributes.latitude" in got["fields"]


def test_a_logbook_keeps_nothing(store: MemoryStore) -> None:
    tools = HouseTools(house(), Rules((), (), irreversible.load()), LOOK, STATE, "", HOME)
    got = asyncio.run(tools.call(ToolCall("h1", "house_history", {"kind": "logbook", "hours": 1})))
    assert "kept" not in json.loads(got.content) and store.objects == {}


def test_a_history_logs_that_it_kept_and_no_handle(store: MemoryStore, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level("INFO"):
        got = read("device_tracker.phone")
    (line,) = [getattr(r, "fields") for r in caplog.records if r.getMessage() == "tools.call"]
    assert line["kept"] is True and line["readings"] == 2
    assert got["kept"] not in logged(caplog) and "40.1" not in logged(caplog)


def run_over(handle: str) -> ToolResult:
    tools = RunCodeTools(HOME, 20, 30, RUNS)
    return asyncio.run(tools.call(ToolCall("c1", NAME, {"language": "python", "script": "print(1)", "inputs": [handle]})))


@pytest.mark.parametrize("ids,tainted", [(("device_tracker.phone", "light.hall"), False),
                                         (("device_tracker.phone", "calendar.home"), True)])
def test_a_run_over_a_read_that_took_in_an_outside_domain_is_tainted(store: MemoryStore, tmp_path: Path,
                                                                    ids: tuple[str, ...], tainted: bool) -> None:
    assert "calendar" in STATE.outside_domains and "device_tracker" not in STATE.outside_domains
    services.register(Runs, Book())
    sandbox(tmp_path, RUNS)
    got = run_over(read(*ids)["kept"])
    assert not got.is_error, got.content
    assert got.taints(False) is tainted
