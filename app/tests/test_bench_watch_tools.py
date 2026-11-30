"""Her bench watch tools on a bench's talk: `bench_watch` starts a watch through a camera the person switched on, with her
reason and the longest she goes without looking, capped by data, its baseline the picture now; one camera has one
watch, so starting again replaces it; `bench_watch_stop` ends it by its camera. The turn its wake starts runs on the
bench's talk, tainted, reading only, and begins with her look through that camera."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from ashley.cameras.cameras import NullCameras
from ashley.inference.model import ToolCall, ToolResult
from ashley.senses.wakes import WatchWake
from ashley.tools.tools import Tools
from bench_watch_support import BENCH, CAM, FakeBenches, FakeCameras, Keeping, bench_watch, picture, wired


def tools() -> Tools:
    from ashley.tools.bench_watch import BenchWatchTools

    return BenchWatchTools(1, 7, BENCH)


def call(store: Keeping, name: str, arguments: dict[str, object], titles: dict[str, str] | None = None) -> ToolResult:
    shown = {CAM: "Bench cam"} if titles is None else titles
    with wired(FakeCameras({CAM: picture()}, shown), FakeBenches({BENCH}), store):
        return asyncio.run(tools().call(ToolCall("c1", name, arguments)))


def test_both_tools_are_offered_on_a_bench_while_a_camera_is_switched_on_and_her_interval_is_capped() -> None:
    from ashley.watches.bench_frames import CONFIG as BW

    with wired(FakeCameras({CAM: picture()}, {CAM: "Bench cam"}), FakeBenches({BENCH})):
        offered = asyncio.run(tools().catalogue())
    by_name = {s.name: s for s in offered.specs}
    assert set(by_name) == {"bench_watch", "bench_watch_stop"}
    properties: Any = by_name["bench_watch"].parameters["properties"]
    assert properties["every_s"]["minimum"] == BW.min_every_s and properties["every_s"]["maximum"] == BW.max_every_s
    assert not by_name["bench_watch"].reads and not by_name["bench_watch_stop"].reads
    with wired(NullCameras(), FakeBenches({BENCH})):
        assert asyncio.run(tools().catalogue()).specs == ()


@pytest.mark.changes("bench_watch")
def test_starting_arms_a_watch_on_this_bench_with_her_reason_her_interval_and_the_picture_now() -> None:
    from ashley.watches.bench_frames import target_of
    from ashley.watches.config import CONFIG

    store = Keeping()
    before = datetime.now(UTC)
    got = call(store, "bench_watch", {"camera": CAM, "reason": "the solder joints on the strip", "every_s": 120})
    assert not got.is_error and got.changed and got.outside
    assert json.loads(got.content)["watching"] == "Bench cam"
    [arm] = store.armed
    kind = CONFIG.kinds["bench_watch"]
    assert (arm.kind, arm.target, arm.bench_id, arm.label) == ("bench_watch", target_of(CAM, 120), BENCH, "Bench cam")
    assert arm.brief == "the solder joints on the strip" and arm.until == kind.handoff_until
    assert arm.interval_s == kind.interval_s and arm.tools is None
    assert arm.expires_at - before <= timedelta(hours=kind.max_hours) + timedelta(seconds=5)
    assert arm.baseline is not None and arm.baseline[CAM]["look"] == 0


def test_a_camera_not_switched_on_an_interval_past_the_cap_or_no_reason_arms_nothing() -> None:
    from ashley.watches.bench_frames import CONFIG as BW

    store = Keeping()
    assert call(store, "bench_watch", {"camera": "webcam.9_9", "reason": "r", "every_s": 120}).is_error
    assert call(store, "bench_watch", {"camera": CAM, "reason": "r", "every_s": BW.max_every_s + 1}).is_error
    assert call(store, "bench_watch", {"camera": CAM, "reason": "", "every_s": 120}).is_error
    assert call(store, "bench_watch", {"camera": CAM, "every_s": 120}).is_error
    assert store.armed == []


@pytest.mark.changes("bench_watch_stop")
def test_starting_again_on_the_same_camera_replaces_the_watch_and_stopping_ends_it_by_camera() -> None:
    from ashley.watches.bench_frames import target_of

    old = bench_watch(target_of(CAM, 300))
    store = Keeping(alive=(old,))
    assert not call(store, "bench_watch", {"camera": CAM, "reason": "r", "every_s": 120}).is_error
    assert store.disarmed == [("bench_watch", target_of(CAM, 300))]
    stopping = Keeping(alive=(old,))
    stopped = call(stopping, "bench_watch_stop", {"camera": CAM})
    assert not stopped.is_error and stopped.changed
    assert stopping.disarmed == [("bench_watch", target_of(CAM, 300))]
    assert call(Keeping(), "bench_watch_stop", {"camera": CAM}).is_error


def test_its_wake_begins_her_turn_on_the_bench_with_a_look_through_its_camera_reading_only_and_tainted() -> None:
    from ashley.channels.wake import watch_turn
    from ashley.criteria.record import Change
    from ashley.watches.bench_frames import target_of
    from ashley.watches.rows import changed_wake

    watch = bench_watch(target_of(CAM, 300), {CAM: {"look": 0, "moved": False, "frame": "00"}})
    moved = (Change(CAM, "changed", {"look": 0, "moved": False, "frame": "00"}, {"look": 1, "moved": True, "frame": "ff"}),)
    wake = WatchWake(1, 7, watch.id, "changed", changed_wake(1, watch.armed_at, False, moved))
    turn = watch_turn.inbound(9, watch, wake, on_bench=True)
    assert turn.seen == (CAM, None) and turn.bench_id == BENCH
    assert turn.reads_only and turn.tools_only is None and turn.taint == "watch"
    assert CAM not in turn.text


@pytest.mark.xfail(strict=True, reason="a paused wake still begins with a look")
def test_a_paused_bench_watch_begins_its_turn_without_a_look() -> None:
    from ashley.channels.wake import watch_turn
    from ashley.watches.bench_frames import target_of

    watch = bench_watch(target_of(CAM, 300))
    paused = WatchWake(1, 7, watch.id, "paused", {"what": "paused", "reason": "unreachable"})
    assert watch_turn.inbound(9, watch, paused, on_bench=True).seen is None
