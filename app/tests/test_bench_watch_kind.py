"""The `bench_watch` kind: it grabs a still from a camera the person switched on and compares it with the picture at her
last look in code, so a check wakes her only when the picture changed past a threshold kept in data or when the longest
interval she picked has passed; a closed bench reads as gone and ends the watch without waking her; a camera switched
off or a source gone fails the read and is never read as gone; and the turn a wake starts begins with her look through
that camera. Each read logs the watch id and its outcome, never the camera or a byte."""

import asyncio
import logging
from dataclasses import replace
from datetime import timedelta

import pytest
from ashley.cameras.cameras import NullCameras
from ashley.watches.diff import Items
from ashley.watches.judge import judge
from ashley.watches.model import Baseline, Quiet, Read, ReadFailed, Watch, Woke
from bench_watch_support import BENCH, CAM, NOW, QUARTER, FakeBenches, FakeCameras, bench_watch, picture, wired


def read(still: bytes, watch: Watch, at_s: float, open_ids: frozenset[int] = frozenset({BENCH})) -> Read:
    """What the kind reads for `watch` with the camera showing `still`, `at_s` after `NOW`."""
    from ashley.watches.bench_watch import BenchWatch

    kind = BenchWatch(clock=lambda: NOW + timedelta(seconds=at_s))
    with wired(FakeCameras({CAM: still}, {CAM: "Bench cam"}), FakeBenches(set(open_ids))):
        return asyncio.run(kind.read([watch]))[watch.id]


def items(got: Read) -> Items:
    assert not isinstance(got, ReadFailed) and isinstance(got, dict)
    return got


def test_the_same_picture_fingerprints_alike_and_a_hand_in_a_quarter_of_it_changes_enough_cells() -> None:
    from ashley.watches.bench_frames import CONFIG as BW
    from ashley.watches.bench_frames import cells_changed, fingerprint

    still = fingerprint(picture(), BW.grid)
    assert still == fingerprint(picture(), BW.grid) and len(still) == 2 * BW.grid * BW.grid
    assert cells_changed(still, fingerprint(picture(QUARTER), BW.grid), BW.cell_delta) >= BW.cells_changed
    assert cells_changed(still, fingerprint(picture(shade=95), BW.grid), BW.cell_delta) < BW.cells_changed
    with pytest.raises(ValueError):
        fingerprint(b"not a picture", BW.grid)


def test_a_target_names_the_camera_and_her_interval_and_reads_back_and_her_interval_is_capped_by_data() -> None:
    from ashley.watches.bench_frames import CONFIG as BW
    from ashley.watches.bench_frames import every_of, parse, target_of

    assert parse(target_of(CAM, 120)) == (CAM, 120) and target_of(CAM, 120) == target_of(CAM, 120)
    assert parse("webcam.3_0") is None and parse('{"camera": "x"}') is None
    assert every_of(BW.min_every_s) == BW.min_every_s and every_of(BW.max_every_s) == BW.max_every_s
    for wrong in (BW.min_every_s - 1, BW.max_every_s + 1, True, "60", 90.5):
        with pytest.raises(ValueError):
            every_of(wrong)


def test_only_a_change_past_the_threshold_or_her_interval_wakes_her() -> None:
    from ashley.watches.bench_frames import target_of

    target = target_of(CAM, 300)
    first = items(read(picture(), bench_watch(target), 0))
    assert isinstance(judge(first, bench_watch(target)), Baseline)
    looking = bench_watch(target, first)
    assert judge(read(picture(shade=95), looking, 10), looking) == Quiet(False)
    moved = judge(read(picture(QUARTER), looking, 120), looking)
    assert isinstance(moved, Woke) and not moved.ends
    [change] = moved.changes
    assert change.after is not None and change.after["moved"] is True and change.after["look"] == 1
    after = bench_watch(target, moved.items, woke_s=120)
    assert judge(read(picture(QUARTER), after, 120 + 299), after) == Quiet(False)
    due = judge(read(picture(QUARTER), after, 120 + 300), after)
    assert isinstance(due, Woke)
    assert due.changes[0].after is not None and due.changes[0].after["moved"] is False
    assert due.changes[0].after["look"] == 2


@pytest.mark.xfail(strict=True, reason="nothing spaces out looks at a moving picture yet")
def test_hands_moving_in_every_frame_wake_her_at_most_once_per_min_look_s() -> None:
    from ashley.watches.bench_frames import CONFIG as BW
    from ashley.watches.bench_frames import target_of

    gap: int = getattr(BW, "min_look_s", 60)
    target = target_of(CAM, BW.max_every_s)
    watch = bench_watch(target, items(read(picture(), bench_watch(target), 0)))
    looks: list[int] = []
    block = QUARTER
    for at_s in range(10, 4 * gap, 10):
        block = (40, 30, 80, 60) if block == QUARTER else QUARTER
        check = judge(read(picture(block), watch, at_s), watch)
        if isinstance(check, Woke):
            looks.append(at_s)
            watch = bench_watch(target, check.items, woke_s=at_s)
    assert looks and all(b - a >= gap for a, b in zip([0, *looks], looks))
    assert looks[0] == gap


def test_her_interval_counts_from_the_arming_until_the_first_look() -> None:
    from ashley.watches.bench_frames import target_of

    target = target_of(CAM, 60)
    first = items(read(picture(), bench_watch(target), 0))
    armed = bench_watch(target, first)
    assert judge(read(picture(), armed, 59), armed) == Quiet(False)
    assert isinstance(judge(read(picture(), armed, 60), armed), Woke)


def test_a_closed_bench_reads_as_gone_and_ends_the_watch_without_waking_her() -> None:
    from ashley.watches.bench_frames import target_of

    target = target_of(CAM, 300)
    first = items(read(picture(), bench_watch(target), 0))
    looking = bench_watch(target, first)
    closed = read(picture(QUARTER), looking, 10, frozenset())
    assert closed == {}
    assert judge(closed, looking) == Quiet(True)


def test_a_camera_switched_off_a_source_gone_or_a_picture_that_is_not_one_fails_the_read() -> None:
    from ashley.watches.bench_frames import target_of
    from ashley.watches.bench_watch import BenchWatch

    kind = BenchWatch(clock=lambda: NOW)
    watch = bench_watch(target_of(CAM, 300))
    with wired(FakeCameras({CAM: picture()}, {}), FakeBenches({BENCH})):
        assert asyncio.run(kind.read([watch])) == {1: ReadFailed("refused")}
    with wired(NullCameras(), FakeBenches({BENCH})):
        assert asyncio.run(kind.read([watch])) == {1: ReadFailed("not_connected")}
    with wired(FakeCameras({CAM: b"not a picture"}, {CAM: "Bench cam"}), FakeBenches({BENCH})):
        assert asyncio.run(kind.read([watch])) == {1: ReadFailed("bad_result")}
        assert asyncio.run(kind.read([replace(watch, target="webcam.3_0")])) == {1: ReadFailed("bad_result")}


def test_the_kind_reads_outside_is_armed_only_by_her_bench_tool_and_its_turn_begins_looking() -> None:
    from ashley.watches.bench_frames import target_of
    from ashley.watches.bench_watch import BenchWatch
    from ashley.watches.registry import KINDS

    kind = KINDS.get("bench_watch")
    assert isinstance(kind, BenchWatch) and kind.outside is True
    assert asyncio.run(kind.available(1, 7)) is False
    assert kind.seen(bench_watch(target_of(CAM, 300))) == (CAM, None)
    assert KINDS.get("claude_session").seen(bench_watch(target_of(CAM, 300))) is None


def test_the_note_says_whether_the_picture_changed_or_her_interval_came() -> None:
    from ashley.criteria.record import Change
    from ashley.watches.bench_frames import target_of
    from ashley.watches.bench_watch import DUE_NOTE, MOVED_NOTE, BenchWatch

    kind, watch = BenchWatch(), bench_watch(target_of(CAM, 300))

    def change(moved: bool) -> list[Change]:
        return [Change(CAM, "changed", {"look": 0, "moved": False, "frame": "00"}, {"look": 1, "moved": moved, "frame": "ff"})]

    assert kind.note(watch, change(True)) == MOVED_NOTE and kind.note(watch, change(False)) == DUE_NOTE
    assert kind.said(watch, change(True)) != kind.said(watch, change(False))
    assert CAM not in kind.said(watch, change(True))


def test_each_read_logs_the_watch_and_its_outcome_and_never_the_camera(caplog: pytest.LogCaptureFixture) -> None:
    from ashley.watches.bench_frames import target_of

    caplog.set_level(logging.INFO)
    target = target_of(CAM, 300)
    first = items(read(picture(), bench_watch(target, watch_id=41), 0))
    read(picture(QUARTER), bench_watch(target, first, watch_id=41), 120)
    lines = [getattr(r, "fields") for r in caplog.records if r.getMessage() == "bench_watch.frame"]
    assert len(lines) == 2 and all(f["watch"] == 41 for f in lines)
    assert [f["outcome"] for f in lines] == ["baseline", "moved"]
    assert not any(CAM in f"{r.getMessage()} {getattr(r, 'fields', '')}" for r in caplog.records)
