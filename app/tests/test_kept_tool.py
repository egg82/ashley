"""Keeping a read's records (`ashley.tools.kept`): `keep` stores them as JSON lines under the household and answers a
handle, the row count and every field seen; `claimed` turns a handle back into a run input or says why not; neither
logs a handle, a key or a record's content."""

import asyncio
import hashlib
import json
from datetime import UTC, datetime

import pytest
from ashley import services
from ashley.connections.deployment_secrets import DeploymentSecrets
from ashley.files import config as files_config, kept as kept_files
from ashley.files.memory import MemoryStore
from ashley.runs.model import InputFile
from ashley.tools import kept
from kept_support import HOME, KEY, logged, wired

TTL = files_config.load().kept_ttl_s
NOW = 1_800_000_000.0
RECORDS: list[dict[str, object]] = [
    {"id": "device_tracker.phone", "at": datetime(2026, 12, 1, tzinfo=UTC), "state": "work",
     "attributes": {"latitude": 1.5, "gps_accuracy": 8, "secret_word": "plover"}},
    {"id": "person.someone", "state": "home", "attributes": {"source": "device_tracker.phone"}}]


@pytest.fixture
def store() -> MemoryStore:
    return wired()


def keep(records: list[dict[str, object]] = RECORDS, outside: bool = False) -> dict[str, object] | None:
    return asyncio.run(kept.keep(HOME, records, outside, clock=lambda: NOW))


def claimed(handle: str, household: int = HOME, now: float = NOW) -> object:
    return asyncio.run(kept.claimed(household, handle, clock=lambda: now))


def test_keep_answers_a_handle_the_row_count_and_every_field_nested_ones_dotted(store: MemoryStore) -> None:
    got = keep()
    assert got is not None and set(got) == {"kept", "rows", "fields"} and got["rows"] == 2
    assert got["fields"] == ["at", "attributes.gps_accuracy", "attributes.latitude",
                             "attributes.secret_word", "attributes.source", "id", "state"]


def test_the_stored_file_is_one_json_record_per_line_under_the_households_kept_key(store: MemoryStore) -> None:
    keep()
    ((key, data),) = store.objects.items()
    assert key == kept_files.key_of(HOME, hashlib.sha256(data).hexdigest())
    rows = [json.loads(line) for line in data.decode().splitlines()]
    assert rows[0]["attributes.gps_accuracy"] == 8 and rows[0]["at"] == "2026-12-01 00:00:00+00:00"
    assert rows[1] == {"id": "person.someone", "state": "home", "attributes.source": "device_tracker.phone"}
    assert data.endswith(b"\n") and len(rows) == 2


def test_every_field_the_answer_lists_is_a_key_a_script_reads(store: MemoryStore) -> None:
    got = keep()
    assert got is not None
    ((_, data),) = store.objects.items()
    keys = {k for line in data.decode().splitlines() for k in json.loads(line)}
    assert sorted(keys) == got["fields"] and "attributes.latitude" in keys


def test_a_handle_claims_its_file_as_a_kept_run_input_and_says_whether_it_is_outside(store: MemoryStore) -> None:
    for outside in (False, True):
        got = keep(outside=outside)
        assert got is not None
        ((key, data),) = store.objects.items()
        want = InputFile(HOME, key.rsplit("/", 1)[1], len(data), kept=True)
        assert claimed(str(got["kept"])) == (want, outside)


def test_the_handle_lasts_the_configured_time_to_live(store: MemoryStore) -> None:
    got = keep()
    assert got is not None
    assert isinstance(claimed(str(got["kept"]), now=NOW + TTL - 1), tuple)
    assert claimed(str(got["kept"]), now=NOW + TTL) == "expired"


def test_a_file_the_store_no_longer_holds_is_gone_and_a_store_that_is_down_unavailable(store: MemoryStore) -> None:
    got = keep()
    assert got is not None
    store.down = True
    assert claimed(str(got["kept"])) == "unavailable"
    store.down = False
    store.objects.clear()
    assert claimed(str(got["kept"])) == "gone"


def test_a_handle_is_refused_for_another_household_or_when_forged(store: MemoryStore) -> None:
    got = keep()
    assert got is not None
    assert claimed(str(got["kept"]), household=HOME + 1) == "not_yours"
    assert claimed(str(got["kept"]) + "x") == "invalid"


def test_nothing_is_kept_without_records_a_link_key_or_a_store(store: MemoryStore) -> None:
    assert keep([]) is None and store.objects == {}
    store.down = True
    assert keep() is None
    store.down = False
    services.register(DeploymentSecrets, DeploymentSecrets(link_key=""))
    assert keep() is None and store.objects == {}


def test_without_a_link_key_every_handle_is_invalid(store: MemoryStore) -> None:
    got = keep()
    assert got is not None
    services.register(DeploymentSecrets, DeploymentSecrets(link_key=""))
    assert claimed(str(got["kept"])) == "invalid"


def test_logs_carry_counts_and_reasons_never_a_handle_a_key_or_a_value(store: MemoryStore,
                                                                     caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level("INFO", logger="ashley.tools"):
        got = keep()
        assert got is not None
        handle = str(got["kept"])
        claimed(handle, household=HOME + 1)
        store.objects.clear()
        claimed(handle)
    events = [(r.getMessage(), getattr(r, "fields")) for r in caplog.records]
    assert [e for e, _ in events] == ["kept.stored", "kept.refused", "kept.refused"]
    assert events[0][1]["rows"] == 2 and events[0][1]["bytes"] > 0
    assert [f["reason"] for _, f in events[1:]] == ["not_yours", "gone"]
    text = logged(caplog)
    for secret in (handle, handle.split(".")[0], handle.split(".")[1], KEY, "plover", "device_tracker", "kept/"):
        assert secret not in text
