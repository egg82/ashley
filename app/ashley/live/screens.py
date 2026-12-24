"""The Screens service (`ashley.services`): which people, and which devices' screens (the kiosk), have a page open right
now, across every pod of both sites. Live's fan-out is per process, so it cannot say; this is the shared record of it.
Each open stream holds a row (`opened`, `device_opened`), refreshes it while it lives (`beat`, at the stream's heartbeat) and removes it when it ends (`closed`). A row
not refreshed within `present_s` (`live.json`) is a screen whose pod died, and counts as closed. A turn nobody is
watching uses it to decide whether to notify the person's phone as well (`decisions.md`, "Web push"); a reminder routed to
a screen, whether its page is in the foreground to say it (`ashley.channels.wake.screen_delivery`).

A page names itself with a `token` it makes at load (the stream's `screen` parameter) and reports whether it is in the
foreground against that token (`person_visible`, `device_visible`); `open_screens` lists the household's open screens
with that report, which is how an announcement or a picture finds the screen someone is looking at (`decisions.md`, "Open
screens learn what changed through Live")."""

from abc import abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from ..services import Service


class ScreensUnavailable(Exception):
    """The record could not be reached or written, or is not wired. Transient: whether anyone is looking is then unknown."""


@dataclass(frozen=True)
class OpenScreen:
    """One open screen: of `person_id` (their web page) or of `device_id` (a paired kiosk), exactly one of them.
    `visible` is what the page last reported, None until it has reported."""

    person_id: int | None
    device_id: int | None
    visible: bool | None
    bench_chat: int | None = None
    """The chat whose bench view the page last reported showing."""

    @property
    def kind(self) -> Literal["web", "kiosk"]:
        return "web" if self.person_id is not None else "kiosk"


@dataclass(frozen=True)
class ScreenFeed:
    """The camera, by its id, whose live feed a screen shows until `until`, raised by `cause` (a detector class, or `asked`)
    at `at`; both None for a feed shown before they were kept. `picture` is a still picture of that camera in place of its
    live video: one taken now, or the one of `recording`, which its detector captured."""

    camera_id: str
    until: datetime
    cause: str | None = None
    at: datetime | None = None
    picture: bool = False
    recording: str | None = None


class Screens(Service):
    @classmethod
    def null(cls) -> "Screens":
        return NullScreens()

    @abstractmethod
    async def opened(self, household_id: int, person_id: int, token: str | None = None) -> int:
        """Record a screen of `person_id` of `household_id` opening; its id. The page reports its visibility afresh
        under its `token` once the feed is open. Also drops the household's rows left by pods that died. Raises
        ScreensUnavailable."""

    @abstractmethod
    async def device_opened(self, household_id: int, device_id: int, token: str | None = None) -> int:
        """Record a screen of the device `device_id` of `household_id` opening; its id, `token` as for `opened`. Also drops
        the household's rows left by pods that died. Raises ScreensUnavailable."""

    @abstractmethod
    async def person_visible(self, person_id: int, token: str, visible: bool, bench_chat: int | None = None) -> None:
        """The page of `person_id` that opened under `token` is in the foreground or not, and shows the bench view of
        chat `bench_chat` (None: none). Changes nothing when that
        person has no such screen open, and never another person's. Raises ScreensUnavailable."""

    @abstractmethod
    async def device_visible(self, device_id: int, token: str, visible: bool) -> None:
        """`person_visible` for a screen of the device `device_id`. Raises ScreensUnavailable."""

    @abstractmethod
    async def open_screens(self, household_id: int, within_s: float) -> tuple[OpenScreen, ...]:
        """The household's screens open or refreshed in the last `within_s`, from any pod of either site. Raises
        ScreensUnavailable."""

    async def show_feed(self, household_id: int, camera_id: str, until: datetime, people: tuple[int, ...],
                        devices: tuple[int, ...], within_s: float, cause: str | None = None,
                        at: datetime | None = None, picture: bool = False, recording: str | None = None) -> int:
        """Put the feed of the camera `camera_id` (or its `picture`, as `ScreenFeed` names one) on the household's screens of `people` and of `devices` that are open
        (refreshed in the last `within_s`) and in the foreground, until `until`, replacing any feed they show, and say
        `cause` raised it at `at`; how many screens it went to. Raises ScreensUnavailable."""
        raise ScreensUnavailable("screens do not show feeds")

    async def feed_of(self, token: str, now: datetime, person_id: int | None = None,
                      device_id: int | None = None) -> ScreenFeed | None:
        """The feed the screen that opened under `token`, of `person_id` or of the device `device_id`, shows at `now`;
        None when it shows none, its time is up, or the token names none of theirs. Raises ScreensUnavailable."""
        raise ScreensUnavailable("screens do not show feeds")

    async def dismiss_feed(self, token: str, person_id: int | None = None, device_id: int | None = None) -> None:
        """Take the feed off the screen under `token` (as `feed_of` names it): a person's, off all of that person's own
        screens and nobody else's; a device's, off its own rows only. Raises ScreensUnavailable."""
        raise ScreensUnavailable("screens do not show feeds")

    async def clear_feed(self, household_id: int) -> int:
        """Take the feed off every screen of the household; how many showed one. Raises ScreensUnavailable."""
        raise ScreensUnavailable("screens do not show feeds")

    @abstractmethod
    async def beat(self, screen_id: int) -> None:
        """The screen is still open. Raises ScreensUnavailable."""

    @abstractmethod
    async def closed(self, screen_id: int) -> None:
        """The screen has ended. Raises ScreensUnavailable."""

    @abstractmethod
    async def looking(self, person_id: int, within_s: float) -> bool:
        """Whether a screen of `person_id` was open or refreshed in the last `within_s`. Raises ScreensUnavailable."""


class NullScreens(Screens):
    """What an unwired process sees: every call raises, so nobody is taken to be away."""

    async def opened(self, household_id: int, person_id: int, token: str | None = None) -> int:
        raise ScreensUnavailable("screens are not wired")

    async def device_opened(self, household_id: int, device_id: int, token: str | None = None) -> int:
        raise ScreensUnavailable("screens are not wired")

    async def person_visible(self, person_id: int, token: str, visible: bool, bench_chat: int | None = None) -> None:
        raise ScreensUnavailable("screens are not wired")

    async def device_visible(self, device_id: int, token: str, visible: bool) -> None:
        raise ScreensUnavailable("screens are not wired")

    async def open_screens(self, household_id: int, within_s: float) -> tuple[OpenScreen, ...]:
        raise ScreensUnavailable("screens are not wired")

    async def beat(self, screen_id: int) -> None:
        raise ScreensUnavailable("screens are not wired")

    async def closed(self, screen_id: int) -> None:
        raise ScreensUnavailable("screens are not wired")

    async def looking(self, person_id: int, within_s: float) -> bool:
        raise ScreensUnavailable("screens are not wired")
