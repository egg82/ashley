"""Who a camera's feed and her announcement reach, and whose dismissal takes it off what: every foregrounded page of a
household member, home or away, plus the kiosk; and a person's dismissal clears all of that person's own screens, never
the kiosk's or another person's."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from ashley import services
from ashley.channels.devices import Devices
from ashley.channels.kiosk import feed
from ashley.channels.kiosk.announce import chosen
from ashley.db.pool import PoolDatabase
from ashley.live.events import Shown
from ashley.live.live import Live
from ashley.live.postgres_screens import PostgresScreens
from ashley.live.screens import OpenScreen, Screens
from ashley.channels.model import Device, Listed
from ashley.senses.presence import Presence
from contract.conversations_support import db_url as db_url, household, migrated_template as migrated_template
from contract.conversations_support import person
from files_support import sync
from house_devices_support import HouseDevices
from live_support import FakeLive
from respond_support import FakePresence
from screen_bench_support import device as make_device

NOW = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)
CAMERA = "camera.zq_porch"
HOUSE, KIOSK, ANN, BEA = 1, 7, 11, 12
LATER = NOW.replace(year=2027)


@asynccontextmanager
async def world(url: str, with_kiosk: bool, *names: str,
                home_names: tuple[str, ...] = ()) -> AsyncGenerator[tuple[int, int | None, dict[str, int], PostgresScreens]]:
    home = household(url)
    people = {name: person(url, home, name) for name in names}
    kiosk = make_device(url, home) if with_kiosk else None
    database = PoolDatabase(url)
    await database.open()
    screens = PostgresScreens(database)
    listed = [Listed(Device(kiosk, home, "tablet", "hallway", "present", "text", "chat"), "other")] if kiosk else []
    registered = ((Screens, screens), (Live, FakeLive()),
                  (Presence, FakePresence(frozenset(people[n] for n in home_names))),
                  (Devices, HouseDevices({home: listed})))
    for interface, service in registered:
        services.register(interface, service)
    try:
        yield home, kiosk, people, screens
    finally:
        for interface, _ in registered:
            services.unregister(interface)
        await database.close()


async def foreground_person(screens: PostgresScreens, home: int, who: int) -> str:
    token = str(uuid4())
    await screens.opened(home, who, token)
    await screens.person_visible(who, token, True)
    return token


@pytest.mark.xfail(strict=True, reason="a person at home on their bench gets no feed")
@sync
async def test_a_person_at_home_on_their_bench_gets_the_feed_with_a_kiosk(db_url: str) -> None:
    async with world(db_url, True, "Ann", home_names=("Ann",)) as (home, kiosk, people, screens):
        assert kiosk is not None
        hall = str(uuid4())
        await screens.device_opened(home, kiosk, hall)
        await screens.device_visible(kiosk, hall, True)
        bench = await foreground_person(screens, home, people["Ann"])
        assert await feed.show(home, CAMERA, await feed.screens_of(home), NOW, "ring", NOW) == 2
        assert await screens.feed_of(bench, NOW, person_id=people["Ann"]) is not None


@pytest.mark.xfail(strict=True, reason="a household with no kiosk gets the feed nowhere")
@sync
async def test_a_household_with_no_kiosk_shows_the_feed_on_its_peoples_foreground_pages(db_url: str) -> None:
    async with world(db_url, False, "Ann", "Bea", home_names=("Ann", "Bea")) as (home, _, people, screens):
        ann = await foreground_person(screens, home, people["Ann"])
        bea = await foreground_person(screens, home, people["Bea"])
        assert await feed.show(home, CAMERA, await feed.screens_of(home), NOW, "ring", NOW) == 2
        assert await screens.feed_of(ann, NOW, person_id=people["Ann"]) is not None
        assert await screens.feed_of(bea, NOW, person_id=people["Bea"]) is not None


@pytest.mark.xfail(strict=True, reason="her line skips a person at home")
def test_her_line_goes_to_every_foregrounded_page_of_a_person_home_or_away() -> None:
    screens = (OpenScreen(None, KIOSK, True), OpenScreen(ANN, None, True), OpenScreen(BEA, None, True),
               OpenScreen(BEA, None, False))
    assert list(chosen(HOUSE, KIOSK, screens, frozenset({ANN}))) == [
        Shown(HOUSE, None, KIOSK), Shown(HOUSE, ANN), Shown(HOUSE, BEA)]
    assert list(chosen(HOUSE, KIOSK, screens, frozenset({ANN, BEA}))) == [
        Shown(HOUSE, None, KIOSK), Shown(HOUSE, ANN), Shown(HOUSE, BEA)]
    assert list(chosen(HOUSE, KIOSK, screens, frozenset())) == [Shown(HOUSE, ANN), Shown(HOUSE, BEA)]


@pytest.mark.xfail(strict=True, reason="a person's dismissal clears only the one screen")
@sync
async def test_a_persons_dismissal_clears_their_other_screens_and_not_the_kiosks_or_anyone_elses(db_url: str) -> None:
    async with world(db_url, True, "Ann", "Bea") as (home, kiosk, people, screens):
        assert kiosk is not None
        hall = str(uuid4())
        await screens.device_opened(home, kiosk, hall)
        await screens.device_visible(kiosk, hall, True)
        ann = people["Ann"]
        desk, phone = await foreground_person(screens, home, ann), await foreground_person(screens, home, ann)
        bea = await foreground_person(screens, home, people["Bea"])
        await screens.show_feed(home, CAMERA, LATER, (ann, people["Bea"]), (kiosk,), 60)
        await screens.dismiss_feed(desk, person_id=ann)
        assert await screens.feed_of(phone, NOW, person_id=ann) is None
        assert await screens.feed_of(hall, NOW, device_id=kiosk) is not None
        assert await screens.feed_of(bea, NOW, person_id=people["Bea"]) is not None


@sync
async def test_a_devices_dismissal_stays_on_its_own_row(db_url: str) -> None:
    async with world(db_url, True, "Ann") as (home, kiosk, people, screens):
        assert kiosk is not None
        hall = str(uuid4())
        await screens.device_opened(home, kiosk, hall)
        await screens.device_visible(kiosk, hall, True)
        desk = await foreground_person(screens, home, people["Ann"])
        await screens.show_feed(home, CAMERA, LATER, (people["Ann"],), (kiosk,), 60)
        await screens.dismiss_feed(hall, device_id=kiosk)
        assert await screens.feed_of(hall, NOW, device_id=kiosk) is None
        assert await screens.feed_of(desk, NOW, person_id=people["Ann"]) is not None
