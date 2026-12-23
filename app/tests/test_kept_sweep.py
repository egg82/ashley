"""Kept files are scratch (`ashley.files.sweep.expire_kept`): every copy of one goes once its newest copy on any site is
`kept_ttl_s` old, one younger stays, a bench's files are never touched by it however old, a site that is down is
skipped, and the sweep singleton expires them after each pass (`sweep.run`)."""

import asyncio
from contextlib import AbstractAsyncContextManager, nullcontext
from datetime import UTC, datetime, timedelta

import pytest
from ashley.files import config as files_config, sweep
from ashley.files.kept import key_of
from ashley.files.memory import MemoryStore
from ashley.files.mirror import MirroredStore

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
TTL = 100
CONFIG = files_config.parse({"max_bytes": 10, "link_ttl_s": 60, "repair_interval_s": 5, "sweep_interval_s": 6,
                             "sweep_grace_s": 1, "kept_ttl_s": TTL, "text_types": ["text/plain"],
                             "types": [{"media_type": "image/png", "image": True, "magic": [[0, "89504e47"]]}]})
OLD, YOUNG = key_of(1, "a" * 64), key_of(2, "b" * 64)
BENCH = "bench/1/" + "c" * 64


def put(store: MemoryStore, key: str, age_s: float) -> None:
    store.objects[key] = b"x"
    store.written[key] = NOW - timedelta(seconds=age_s)


def expire(*sites: MemoryStore) -> int | None:
    return asyncio.run(sweep.expire_kept(MirroredStore(list(sites)), CONFIG, lambda: NOW))


def test_a_kept_file_past_its_time_goes_from_every_site_and_a_younger_one_stays() -> None:
    a, b = MemoryStore(), MemoryStore()
    for site in (a, b):
        put(site, OLD, TTL + 1)
        put(site, YOUNG, TTL - 1)
    assert expire(a, b) == 2
    assert set(a.objects) == set(b.objects) == {YOUNG}


def test_a_kept_file_exactly_its_time_old_goes() -> None:
    a = MemoryStore()
    put(a, OLD, TTL)
    assert expire(a) == 1 and a.objects == {}


def test_the_newest_copy_on_any_site_decides() -> None:
    a, b = MemoryStore(), MemoryStore()
    put(a, OLD, 10 * TTL)
    put(b, OLD, TTL - 1)
    assert expire(a, b) == 0 and OLD in a.objects and OLD in b.objects
    put(b, OLD, TTL)
    assert expire(a, b) == 2 and OLD not in a.objects and OLD not in b.objects


def test_a_bench_file_is_never_expired_however_old() -> None:
    a = MemoryStore()
    put(a, BENCH, 1000 * TTL)
    put(a, OLD, TTL + 1)
    assert expire(a) == 1 and set(a.objects) == {BENCH}


def test_a_site_that_is_down_is_skipped_and_the_other_still_expires() -> None:
    a, b = MemoryStore(), MemoryStore()
    for site in (a, b):
        put(site, OLD, TTL + 1)
    a.down = True
    assert expire(a, b) == 1 and OLD not in b.objects
    a.down = False
    assert OLD in a.objects


def test_the_pass_logs_counts_and_no_key(caplog: pytest.LogCaptureFixture) -> None:
    a = MemoryStore()
    put(a, OLD, TTL + 1)
    put(a, YOUNG, 1)
    with caplog.at_level("INFO"):
        expire(a)
    (line,) = [getattr(r, "fields") for r in caplog.records if r.getMessage() == "files.kept_swept"]
    assert (line["seen"], line["expired"], line["deleted"]) == (2, 1, 1) and "ms" in line
    assert all("kept/" not in str(getattr(r, "fields", "")) for r in caplog.records)


def test_the_sweep_singleton_expires_kept_files_after_each_pass() -> None:
    a = MemoryStore()
    put(a, OLD, 10 * 86400)

    async def nothing_named() -> frozenset[str]:
        return frozenset()

    class Candidates:
        async def load(self) -> frozenset[str]:
            return frozenset()

        async def save(self, keys: frozenset[str]) -> None:
            pass

        def holding(self, key: str) -> AbstractAsyncContextManager[bool]:
            return nullcontext(False)

    async def stop(seconds: float) -> None:
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(sweep.run(a, {"bench/": nothing_named}, Candidates(), CONFIG, sleep=stop))
    assert a.objects == {}
