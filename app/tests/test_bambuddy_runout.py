"""A printer out of filament as a camera detection, over the fake Bambuddy of `test_bambuddy_failures`: a fault whose HMS
short code is one of `runout.json`'s is told once with the printer, the slot that ran out and whether the print is paused
as data; a fault that stays, flickers inside `fault_grace_s`, is read after a restart or by both sites, or is left open
past `keep_s` is not told again, and one that comes back after the grace is. A printer whose status cannot be read stops
neither the others' runouts nor the ended prints."""

import asyncio
import logging
from collections.abc import AsyncGenerator, Mapping
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from files_support import sync
from ashley import services
from ashley.bambuddy import runout, wire
from ashley.bambuddy.cameras import NAME, BambuddyCameras
from ashley.cameras.cameras import Cameras
from ashley.cameras.detection_settings import load
from ashley.cameras.detections import Detections
from ashley.cameras.model import Detection, Runout
from ashley.cameras.routed import RoutedCameras
from ashley.channels.kiosk import detected
from ashley.channels.wake import runner
from ashley.people.model import QuietHours
from bambuddy_support import FakeBambuddy, status
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from test_bambuddy_failures import LOFT, PRINTING, SHED, ended, printers
from test_camera_detections import outcomes, settled
from test_detection_speaks import SAYS, Spoken, spoken

RUNNING_OUT = replace(PRINTING, speak_on=frozenset({"runout", "failed"}), look_now_on=frozenset({"failed"}),
                      no_look_on=frozenset({"runout"}), fault_grace_s=900)
AMS_RUNOUT = {"code": "0x8011", "attr": 0x07008011}
"""The fault 0700_8011 as Bambuddy states it."""
PRINTER_RUNOUT = {"code": "0x8004", "attr": 0x03008004}
BEGAN = datetime(2026, 11, 21, 15, tzinfo=UTC)


def out_of(*faults: Mapping[str, object], state: str | None = "PAUSE", previous: int | None = 2,
           printer_id: int = 1) -> dict[str, object]:
    errors = [{**f, "module": 7, "severity": 2, "description": "made up"} for f in faults]
    return {**status(printer_id), "state": state, "hms_errors": errors, "previous_tray": previous}


def stand(fake: FakeBambuddy, body: dict[str, object], printer_id: int = 1) -> None:
    fake.answers[f"/api/v1/printers/{printer_id}/status"] = body


@asynccontextmanager
async def printing(url: str, monkeypatch: pytest.MonkeyPatch, body: dict[str, object]) -> AsyncGenerator[tuple[Spoken, FakeBambuddy]]:
    async with printers(url, monkeypatch, []) as (s, fake):
        stand(fake, body)
        yield s, fake


def test_the_shipped_settings_tell_a_runout_with_no_look_and_hold_it_in_quiet_hours() -> None:
    got = load()
    assert "runout" in got.speak_on and "runout" in got.no_look_on
    assert "runout" not in got.look_now_on | got.show_feed_on | got.speak_in_quiet_on
    assert got.fault_grace_s > max(got.tick_s, 600)


@pytest.mark.parametrize("state, previous, data", [
    ("PAUSE", 2, 'ran_out_slot="AMS 1 slot 3", print_paused=yes'),
    ("PAUSE", None, "ran_out_slot=unknown, print_paused=yes"),
    ("RUNNING", 2, "ran_out_slot=unknown, print_paused=no"),
    (None, 2, "ran_out_slot=unknown, print_paused=unknown")])
@sync
async def test_a_runout_is_told_with_the_printer_the_slot_and_the_pause_as_data_and_no_camera_looked_at(
        state: str | None, previous: int | None, data: str, db_url: str, caplog: pytest.LogCaptureFixture,
        monkeypatch: pytest.MonkeyPatch) -> None:
    caplog.set_level(logging.INFO)
    async with printing(db_url, monkeypatch, out_of(AMS_RUNOUT, state=state, previous=previous)) as (s, fake):
        await s.w.tick(RUNNING_OUT)
        assert await settled(caplog, 1) == ["told"]
        s.model.script = [SAYS]
        assert await runner.sweep() == 1
        assert await s.outcome() == "turn" and await s.outbox() == 1 and s.seen_in() == 0
        assert f'The printer is out of filament: printer="Shed X1C", {data}' in s.note()
        assert "camera_look" not in s.note()
        assert [p for p, _, _ in fake.seen if "snapshot" in p or "thumbnails" in p] == []


def test_a_tray_is_named_by_the_unit_and_slot_the_printer_tools_use() -> None:
    units = [{"id": 1}, {"id": 128}]
    got = wire.Status.model_validate({**status(), "ams": units})
    assert [runout.slot_of(got, t) for t in (4, 7, 128, 254, 0, None)] == [
        "AMS 1 slot 1", "AMS 1 slot 4", "AMS 2 slot 1", "external spool", None, None]


@pytest.mark.parametrize("fault", [
    {"code": "0x0100", "attr": 0x03000100, "description": "Filament ran out"},
    {"code": "0x8011", "description": "Filament ran out"},
    {"code": "none", "attr": 0x07008011}])
@sync
async def test_a_fault_not_in_the_list_by_its_code_is_no_runout_whatever_it_says(
        fault: dict[str, object], db_url: str, caplog: pytest.LogCaptureFixture,
        monkeypatch: pytest.MonkeyPatch) -> None:
    caplog.set_level(logging.INFO)
    body = {**status(), "hms_errors": [fault]}
    async with printing(db_url, monkeypatch, body) as (s, _):
        await s.w.tick(RUNNING_OUT)
        assert outcomes(caplog) == [] and await s.wakes() == 0


@sync
async def test_a_runout_that_stays_is_told_once_across_passes_a_restart_and_both_sites(
        db_url: str, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    caplog.set_level(logging.INFO)
    async with printing(db_url, monkeypatch, out_of(AMS_RUNOUT)) as (s, _):
        await asyncio.gather(detected.tick(RUNNING_OUT, set()), detected.tick(RUNNING_OUT, set()))
        services.register(Cameras, RoutedCameras({NAME: BambuddyCameras()}, 3))
        await detected.tick(RUNNING_OUT, set())
        assert sorted(await settled(caplog, 3)) == ["duplicate", "duplicate", "told"] and await s.wakes() == 1


@sync
async def test_two_runout_codes_first_seen_together_are_told_once(
        db_url: str, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    caplog.set_level(logging.INFO)
    async with printing(db_url, monkeypatch, out_of(AMS_RUNOUT, PRINTER_RUNOUT)) as (s, _):
        await s.w.tick(RUNNING_OUT)
        assert sorted(await settled(caplog, 2)) == ["duplicate", "told"] and await s.wakes() == 1


async def sight(home: int, after_s: float) -> str:
    seen = Detection(SHED, "runout", BEGAN + timedelta(seconds=after_s), fault="0700_8011", runout=Runout(None, True))
    return await detected.act(home, seen, RUNNING_OUT, seen.at)


@sync
async def test_a_runout_that_flickers_is_one_occurrence_and_one_back_after_the_grace_is_told_again(db_url: str) -> None:
    async with spoken(db_url) as s:
        home = s.w.home
        assert await sight(home, 0) == "told"
        assert await sight(home, 900) == "duplicate"
        assert await sight(home, 1800) == "duplicate"
        assert await sight(home, 2701) == "told"
        assert await sight(home, 2761) == "duplicate" and await s.wakes() == 2


@sync
async def test_a_runout_open_past_keep_s_is_not_told_again_and_one_gone_that_long_is_dropped(db_url: str) -> None:
    async with spoken(db_url) as s:
        home, record = s.w.home, services.get(Detections)
        for after in range(0, 3601, 900):
            await sight(home, after)
        assert await record.prune(BEGAN + timedelta(seconds=3600), 1800) == 0
        assert await sight(home, 3660) == "duplicate" and await s.wakes() == 1
        assert await record.prune(BEGAN + timedelta(seconds=3660 + 1801), 1800) == 2


@pytest.mark.parametrize("broken", ["missing", "malformed"])
@sync
async def test_one_printers_unreadable_status_stops_neither_anothers_runout_nor_the_ended_prints(
        broken: str, db_url: str, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    caplog.set_level(logging.INFO)
    async with printers(db_url, monkeypatch, [ended("failed", 20)], (SHED, LOFT)) as (s, fake):
        if broken == "missing":
            fake.missing.add("/api/v1/printers/1/status")
        else:
            stand(fake, {})
        stand(fake, out_of(AMS_RUNOUT, printer_id=2), 2)
        counts = await s.w.tick(RUNNING_OUT)
        assert await settled(caplog, 2) == ["told", "told"] and await s.wakes() == 2
        assert counts["unreachable"] == 0
        assert [r for r in caplog.records if getattr(r, "msg", "") == "bambuddy.status_failed"]


@sync
async def test_a_runout_is_not_said_while_the_household_is_in_its_quiet_hours(db_url: str) -> None:
    async with spoken(db_url, (QuietHours(14, 16, "UTC"),)) as s:
        await sight(s.w.home, 0)
        s.model.script = [SAYS]
        assert await runner.sweep() == 1 and await s.outcome() == "turn" and await s.outbox() == 0
