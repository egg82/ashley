"""A still picture on the screens (`screen_show_picture`) through the camera port and the open-screens record in Postgres,
and read back through the real routes: a camera with no live video and a detector's capture go on the screens a live feed
would; a camera off the household's list, another camera's recording or a camera that gives no still shows nothing; the
record keeps a picture apart from live video, so a reader that knows only live video sees nothing; a page that does not
say it draws pictures is shown none; the bytes go only to the screen shown them, only while it is shown; and no log names
a camera or a recording."""

import io
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

import pytest
from ashley import services
from ashley.cameras.cameras import Cameras
from ashley.channels.kiosk import feed
from ashley.channels.kiosk.feed import NotShowing, Owner
from ashley.home_assistant.house import Event, Snapshot
from ashley.tools import screen_feed_specs
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar
from files_support import sync
from look_pictures_support import noise
from PIL import Image as PilImage
from test_camera_port import BACK, HALL, PORCH
from test_screen_feed_tools import FEED_S, START, World, call, screens_of, shown_on, tools, world

STILL = noise((64, 48))
NOBODY = {"ann": None, "bea": None, "kiosk": None}
GATE = "media-source://nest/d/zq_capture"


@asynccontextmanager
async def stills(url: str) -> AsyncGenerator[World]:
    """`world` with the porch and back cameras giving a still and no live video, and one capture on the porch."""
    async with world(url) as w:
        w.house.no_live = frozenset({PORCH, HALL, BACK})
        w.house.stills = {PORCH: Snapshot(STILL, "image/png"), BACK: Snapshot(STILL, "image/png"), HALL: None}
        w.house.captured[PORCH] = [Event(GATE, "Gate")]
        w.house.previews = {(PORCH, GATE): Snapshot(noise((32, 24)), "image/png")}
        assert services.get(Cameras) is not None
        yield w


def kiosk_of(w: World) -> Owner:
    return Owner(w.home, None, w.kiosk)


def size(data: bytes) -> tuple[int, int]:
    return PilImage.open(io.BytesIO(data)).size


@sync
async def test_a_camera_with_no_live_video_goes_on_the_screens_as_a_picture_and_is_read_back(db_url: str) -> None:
    async with stills(db_url) as w:
        assert screens_of(await call(tools(w), screen_feed_specs.PICTURE, camera=PORCH)) == 3
        assert await shown_on(w, START) == {"ann": PORCH, "bea": PORCH, "kiosk": PORCH}
        got = await feed.current(kiosk_of(w), w.tokens["kiosk"], START, pictures=True)
        assert (got.picture, got.title, got.config, got.cause) == ("now", "Porch", {}, "asked")
        assert size(await feed.still(kiosk_of(w), w.tokens["kiosk"], START)) == (64, 48)
        assert len(w.live.published) == 1


@sync
async def test_a_capture_is_shown_as_recorded_and_its_bytes_are_the_captures(db_url: str) -> None:
    async with stills(db_url) as w:
        assert screens_of(await call(tools(w), screen_feed_specs.PICTURE, camera=PORCH, recording=GATE)) == 3
        got = await feed.current(kiosk_of(w), w.tokens["kiosk"], START, pictures=True)
        assert got.picture == "recorded"
        assert size(await feed.still(kiosk_of(w), w.tokens["kiosk"], START)) == (32, 24)


@sync
@pytest.mark.parametrize("arguments,refusal", [
    ({"camera": BACK}, "no_such_camera"), ({"camera": HALL}, "no_still"),
    ({"camera": PORCH, "recording": "media-source://nest/d/zq_other"}, "no_such_recording"),
    ({"camera": "https://example.test/a.png"}, "no_such_camera"), ({}, "bad_arguments"),
    ({"camera": PORCH, "url": "https://example.test/a.png"}, "bad_arguments")])
async def test_what_she_may_not_name_shows_nothing(db_url: str, arguments: dict[str, object], refusal: str) -> None:
    async with stills(db_url) as w:
        refused = await call(tools(w), screen_feed_specs.PICTURE, **arguments)
        assert refused.is_error and refused.content.startswith(refusal), refused.content
        assert await shown_on(w, START) == NOBODY and w.live.published == []


@sync
async def test_nobody_looking_at_a_screen_is_said_and_nothing_is_announced(db_url: str) -> None:
    async with stills(db_url) as w:
        await w.screens.person_visible(w.ann, w.tokens["ann"], False)
        await w.screens.person_visible(w.bea, w.tokens["bea"], False)
        await w.screens.device_visible(w.kiosk, w.tokens["kiosk"], False)
        nobody = await call(tools(w), screen_feed_specs.PICTURE, camera=PORCH)
        assert nobody.is_error and nobody.content.startswith("no_one_looking") and w.live.published == []


@sync
async def test_the_record_keeps_a_picture_apart_from_live_video_so_an_older_reader_sees_nothing(db_url: str) -> None:
    async with stills(db_url) as w:
        await call(tools(w), screen_feed_specs.PICTURE, camera=PORCH)
        assert scalar(db_url, "SELECT count(*) FROM live_screens WHERE feed_camera IS NOT NULL") == 0
        w.house.no_live = frozenset()
        await call(tools(w), screen_feed_specs.SHOW, camera=HALL)
        assert scalar(db_url, "SELECT count(*) FROM live_screens WHERE feed_picture IS NOT NULL") == 0
        await call(tools(w), screen_feed_specs.PICTURE, camera=PORCH)
        assert scalar(db_url, "SELECT count(*) FROM live_screens WHERE feed_camera IS NOT NULL") == 0


@sync
async def test_a_page_that_draws_no_pictures_is_shown_none_and_no_video_opens_for_one(db_url: str) -> None:
    async with stills(db_url) as w:
        await call(tools(w), screen_feed_specs.PICTURE, camera=PORCH)
        w.house.no_live = frozenset()
        with pytest.raises(NotShowing):
            await feed.current(kiosk_of(w), w.tokens["kiosk"], START)
        with pytest.raises(NotShowing):
            await feed.check(kiosk_of(w), w.tokens["kiosk"], START)
        with pytest.raises(NotShowing):
            await feed.candidate(kiosk_of(w), w.tokens["kiosk"], START, "s", "c", None, None, None)
        with pytest.raises(NotShowing):
            async with feed.relay(kiosk_of(w), w.tokens["kiosk"], "v=0", START):
                pass
        assert w.house.offers == [] and w.house.candidates == []


@sync
async def test_the_bytes_go_only_to_the_screen_shown_them_and_only_while_it_is(db_url: str) -> None:
    async with stills(db_url) as w:
        await call(tools(w), screen_feed_specs.PICTURE, camera=PORCH)
        for owner, token, now in ((kiosk_of(w), w.tokens["ann"], START),
                                  (Owner(w.home, None, w.kiosk + 1), w.tokens["kiosk"], START),
                                  (kiosk_of(w), w.tokens["kiosk"], START + timedelta(seconds=FEED_S))):
            with pytest.raises(NotShowing):
                await feed.still(owner, token, now)
        await feed.dismiss(kiosk_of(w), w.tokens["kiosk"])
        with pytest.raises(NotShowing):
            await feed.still(kiosk_of(w), w.tokens["kiosk"], START)
        assert await shown_on(w, START) == {"ann": PORCH, "bea": PORCH, "kiosk": None}


@sync
async def test_a_live_feed_has_no_picture_to_read(db_url: str) -> None:
    async with stills(db_url) as w:
        w.house.no_live = frozenset()
        await call(tools(w), screen_feed_specs.SHOW, camera=PORCH)
        with pytest.raises(NotShowing):
            await feed.still(kiosk_of(w), w.tokens["kiosk"], START)


@sync
async def test_clearing_takes_a_picture_down_and_a_new_stream_carries_one_over(db_url: str) -> None:
    async with stills(db_url) as w:
        now = datetime.now(UTC)  # a stream carries over what the database's own clock still holds
        await call(tools(w, now), screen_feed_specs.PICTURE, camera=PORCH, recording=GATE)
        await w.screens.device_opened(w.home, w.kiosk, w.tokens["kiosk"])
        carried = await w.screens.feed_of(w.tokens["kiosk"], now, device_id=w.kiosk)
        assert carried is not None and (carried.camera_id, carried.picture, carried.recording) == (PORCH, True, GATE)
        await call(tools(w), screen_feed_specs.CLEAR)
        assert await shown_on(w, now) == NOBODY


@sync
async def test_the_log_names_ids_and_counts_never_a_camera_or_a_capture(db_url: str, caplog: pytest.LogCaptureFixture) -> None:
    async with stills(db_url) as w:
        with caplog.at_level(logging.DEBUG):
            await call(tools(w), screen_feed_specs.PICTURE, camera=PORCH, recording=GATE)
            await feed.still(kiosk_of(w), w.tokens["kiosk"], START)
        logged = "\n".join(f"{r.getMessage()} {getattr(r, 'fields', {})}" for r in caplog.records)
        assert "tools.call" in logged and "camera.feed_reach" in logged
        assert "Porch" not in logged and "zq_porch" not in logged and "zq_capture" not in logged
