"""A printer's finished print as a camera detection, over the fake Bambuddy of `test_bambuddy_failures`: an archive that
ended `completed` is told once, with the print's and the printer's names handed to her as data, with no picture looked
for, waited for or offered, and never while the household is within its quiet hours, at the print's end or as she would say
it. Two prints ending in one pass tell once each, as do a restart inside the lookback and a pass on each site; a cancelled
or aborted print and a file that was never printed tell nothing."""

import asyncio
import logging
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from files_support import sync
from ashley import services
from ashley.bambuddy.cameras import NAME, BambuddyCameras
from ashley.cameras.cameras import Cameras
from ashley.cameras.detection_settings import load
from ashley.cameras.model import Detection
from ashley.cameras.routed import RoutedCameras
from ashley.channels.kiosk import detected
from ashley.channels.devices import Devices
from ashley.channels.wake import detection_turn, runner
from ashley.people.model import QuietHours
from ashley.senses.wakes import DetectionWake
from ashley.tools.camera_specs import LOOK
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from test_bambuddy_failures import LOFT, PRINTING, SHED, ended, printers
from test_camera_detections import outcomes, settled
from test_detection_speaks import SAYS, spoken

ENDINGS = replace(PRINTING, speak_on=frozenset({"completed", "failed"}))


def named_print(status: str, ago_s: float, id_: int, name: str, printer_id: int = 1) -> dict[str, object]:
    return {**ended(status, ago_s, id_, printer_id), "print_name": name}


def test_the_shipped_settings_tell_a_finished_print_without_a_look_and_hold_it_in_quiet_hours() -> None:
    got = load()
    assert "completed" in got.speak_on and "completed" in got.no_look_on
    assert "completed" not in got.look_now_on | got.show_feed_on | got.speak_in_quiet_on


@sync
async def test_a_finished_print_is_told_at_once_with_its_names_as_data_and_no_camera_looked_at(
        db_url: str, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    caplog.set_level(logging.INFO)
    async with printers(db_url, monkeypatch, [named_print("completed", 20, 31, 'Vase "tall"')]) as (s, fake):
        await s.w.tick(ENDINGS)
        assert await settled(caplog, 1) == ["told"]
        s.model.script = [SAYS]
        assert await runner.sweep() == 1
        assert await s.outcome() == "turn" and await s.outbox() == 1 and s.seen_in() == 0
        assert 'print="Vase \\"tall\\"" printer="Shed X1C"' in s.note() and "camera_look" not in s.note()
        assert [p for p, _, _ in fake.seen if "snapshot" in p or "thumbnails" in p] == []
        text = "\n".join(r.getMessage() for r in caplog.records)
        assert "Vase" not in text and "Shed" not in text
        assert [r for r in caplog.records if getattr(r, "fields", {}).get("tainted") == "detection"]


@sync
async def test_a_finish_offers_her_no_tool_and_a_failure_her_look(db_url: str) -> None:
    async with spoken(db_url) as s:
        screen = next(d.device for d in await services.get(Devices).of_household(s.w.home) if d.device.id == s.w.kiosk)
        offered = [detection_turn.inbound(1, DetectionWake(s.w.home, SHED, kind, datetime.now(UTC), None),
                                          screen, "Shed X1C", None, False).tools_only
                   for kind in ("completed", "failed")]
        assert offered == [(), (LOOK,)]


@pytest.mark.parametrize("status", ["cancelled", "aborted", "stopped", "archived", "printing"])
@sync
async def test_a_print_that_did_not_end_well_or_badly_is_not_told(
        status: str, db_url: str, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    caplog.set_level(logging.INFO)
    async with printers(db_url, monkeypatch, [ended(status, 20)]) as (s, _):
        await s.w.tick(ENDINGS)
        assert outcomes(caplog) == [] and await s.wakes() == 0


@pytest.mark.parametrize("second", ["completed", "failed"])
@pytest.mark.parametrize("printer_id", [1, 2])
@sync
async def test_two_prints_that_ended_in_one_pass_are_each_told_once(
        second: str, printer_id: int, db_url: str, caplog: pytest.LogCaptureFixture,
        monkeypatch: pytest.MonkeyPatch) -> None:
    caplog.set_level(logging.INFO)
    archives = [named_print("completed", 20, 31, "Vase"), named_print(second, 40, 32, "Hook", printer_id)]
    async with printers(db_url, monkeypatch, archives, (SHED, LOFT)) as (s, _):
        await s.w.tick(ENDINGS)
        await s.w.tick(ENDINGS)
        assert sorted(await settled(caplog, 4)) == ["duplicate", "duplicate", "told", "told"] and await s.wakes() == 2
        s.model.script = [SAYS, SAYS]
        assert await runner.sweep() == 2 and await runner.sweep() == 0
        assert len(s.model.prompts) == 2
        asked = " ".join(str(p.messages) for p in s.model.prompts)
        assert "Vase" in asked and "Hook" in asked


@sync
async def test_a_restart_inside_the_lookback_does_not_tell_the_finish_again(
        db_url: str, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    caplog.set_level(logging.INFO)
    async with printers(db_url, monkeypatch, [ended("completed", 20)]) as (s, _):
        await s.w.tick(ENDINGS)
        services.register(Cameras, RoutedCameras({NAME: BambuddyCameras()}, 3))
        await detected.tick(ENDINGS, set())
        assert await settled(caplog, 2) == ["told", "duplicate"] and await s.wakes() == 1


@sync
async def test_the_same_finish_read_by_both_sites_at_once_is_one_wake(
        db_url: str, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    caplog.set_level(logging.INFO)
    async with printers(db_url, monkeypatch, [ended("completed", 20)]) as (s, _):
        await asyncio.gather(detected.tick(ENDINGS, set()), detected.tick(ENDINGS, set()))
        assert sorted(await settled(caplog, 2)) == ["duplicate", "told"] and await s.wakes() == 1


@sync
async def test_a_finish_is_not_said_while_the_household_is_in_its_quiet_hours_at_its_end(db_url: str) -> None:
    async with spoken(db_url, (QuietHours(9, 11, "UTC"),)) as s:
        await detected.act(s.w.home, Detection(SHED, "completed", datetime(2026, 11, 21, 10, tzinfo=UTC)), ENDINGS,
                           datetime.now(UTC))
        s.model.script = [SAYS]
        assert await runner.sweep() == 1 and await s.outcome() == "turn" and await s.outbox() == 0


@sync
async def test_a_finish_read_late_is_not_said_once_quiet_hours_have_begun(db_url: str) -> None:
    now = datetime.now(UTC)
    async with spoken(db_url, (QuietHours(now.hour, (now.hour + 2) % 24, "UTC"),)) as s:
        await detected.act(s.w.home, Detection(SHED, "completed", now - timedelta(hours=5)), ENDINGS, now)
        s.model.script = [SAYS]
        assert await runner.sweep() == 1 and await s.outcome() == "turn" and await s.outbox() == 0
