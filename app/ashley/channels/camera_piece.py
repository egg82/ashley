"""What a camera piece shows now, through the Cameras port (`ashley.cameras.cameras`), which lists only the cameras the
household lets her look through, so every read asks afresh whether this one may be shown: a live feed where the camera
gives one (`ashley.tools.camera_feed`), else a still. Nothing of either is kept."""

import asyncio
from collections.abc import AsyncIterator, Mapping
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, field
from typing import Literal

from .. import services
from ..cameras.cameras import Cameras
from ..cameras.model import Camera, CamerasFailed, CamerasUnavailable, NoStill, NoSuchCamera, NotConnected, Still
from ..tools import camera_feed
from ..tools.camera_feed import FeedRefused as FeedRefused

State = Literal["live", "still", "no_picture", "gone", "unreachable"]


@dataclass(frozen=True)
class Shown:
    """`title` is the camera's own, None when it could not be had. `config` is what a browser needs to open the feed
    (`camera_feed.config`), only while `live`; `still` only while `still`."""

    state: State
    title: str | None = None
    config: Mapping[str, object] = field(default_factory=dict[str, object])
    still: Still | None = None


async def shown(household_id: int, camera_id: str, connection_id: int) -> Shown:
    """`gone` for a camera the connection does not list for her: taken away, switched off and never hers to see are one
    answer. `unreachable` when its service or the household's connections did not answer."""
    cameras = services.get(Cameras)
    title: str | None = None
    try:
        title = (await cameras.held(household_id, camera_id, connection_id)).title
        try:
            config = await camera_feed.config(household_id, camera_id, connection_id)
        except camera_feed.FeedRefused as e:
            if e.reason != "no_live_feed":
                return Shown("gone") if e.reason in ("no_such_camera", "not_connected") else Shown("unreachable", title)
        else:
            return Shown("live", title, config)
        return Shown("still", title, still=await cameras.look(household_id, camera_id, connection_id))
    except (NoSuchCamera, NotConnected):
        return Shown("gone")
    except NoStill:
        return Shown("no_picture", title)
    except (CamerasUnavailable, CamerasFailed):
        return Shown("unreachable", title)


async def shown_title(household_id: int, camera_id: str, connection_id: int) -> str | None:
    """The camera's title while it may be shown; empty when no camera that may be has those ids; None when that cannot be
    told."""
    try:
        return (await services.get(Cameras).held(household_id, camera_id, connection_id)).title or camera_id
    except (NoSuchCamera, NotConnected):
        return ""
    except (CamerasUnavailable, CamerasFailed):
        return None


async def check(household_id: int, camera_id: str, connection_id: int) -> None:
    """Raises `camera_feed.FeedRefused` when the camera may no longer be shown, or that cannot be told."""
    try:
        await services.get(Cameras).held(household_id, camera_id, connection_id)
    except (NoSuchCamera, NotConnected) as e:
        raise camera_feed.FeedRefused("no_such_camera") from e
    except (CamerasUnavailable, CamerasFailed) as e:
        raise camera_feed.FeedRefused("unavailable") from e


async def checked(household_id: int, camera_id: str, connection_id: int,
                  signals: AsyncIterator[dict[str, object]], every_s: float) -> AsyncIterator[dict[str, object]]:
    """`signals`, with the camera checked (`check`) each `every_s` while the feed is open. Raises as `check` does, which
    ends the feed."""
    loop = asyncio.get_running_loop()
    due = loop.time() + every_s
    waiting = asyncio.ensure_future(anext(signals, None))
    try:
        while True:
            done, _ = await asyncio.wait({waiting}, timeout=max(0.0, due - loop.time()))
            if loop.time() >= due:
                await check(household_id, camera_id, connection_id)
                due = loop.time() + every_s
            if not done:
                continue
            got = waiting.result()
            if got is None:
                return
            yield got
            waiting = asyncio.ensure_future(anext(signals, None))
    finally:
        waiting.cancel()
        await asyncio.gather(waiting, return_exceptions=True)


async def roster(household_id: int) -> tuple[tuple[Camera, ...], bool]:
    """The cameras a piece may name, and whether a source could not be read. None for a household with no camera source.
    Raises `camera_feed.FeedRefused` (`unavailable`)."""
    try:
        found = await services.get(Cameras).roster(household_id)
    except NotConnected:
        return (), False
    except CamerasUnavailable as e:
        raise camera_feed.FeedRefused("unavailable") from e
    return found.cameras, bool(found.unread)


def relay(household_id: int, camera_id: str, connection_id: int,
          offer: str) -> AbstractAsyncContextManager[AsyncIterator[dict[str, object]]]:
    """`camera_feed.relay` for a piece's camera."""
    return camera_feed.relay(household_id, camera_id, offer, connection_id)


async def candidate(household_id: int, camera_id: str, connection_id: int, session_id: str, line: str,
                    sdp_mid: str | None, sdp_m_line_index: int | None, username_fragment: str | None) -> None:
    """`camera_feed.candidate` for a piece's camera."""
    await camera_feed.candidate(household_id, camera_id, session_id, line, sdp_mid, sdp_m_line_index, username_fragment,
                                connection_id)
