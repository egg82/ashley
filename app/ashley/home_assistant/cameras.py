"""Home Assistant's `camera` entities behind the Cameras port: the household's cameras (`House.states`) that its
`look_cameras` setting names, and a still from the camera proxy (`House.snapshot`), over the one client `Homes` keeps. A
camera the setting does not name is neither listed nor looked through. A camera that gives no still on demand answers
none; nothing here retries. A camera's recordings are the events its own detector captured (`House.events`); a
recording's picture is the middle frame of the event's animated preview, taken with no time stated. A camera's detector
reports as it happens through the event entities of its device, followed over the held sockets (`follow`). A camera
turns when a person set the device that turns it (`camera_turns`): its step number is set and its button pressed, the
other way for an axis the person marked inverted. The proxy's still of a stream is its last keyframe (`components/stream`
`KeyFrameConverter`), so one asked just after a move can be from before it; waiting is the caller's."""

import asyncio
import io
from collections.abc import AsyncGenerator, AsyncIterator, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from datetime import UTC, datetime

from PIL import Image, UnidentifiedImageError

from .. import services
from ..cameras.model import (Camera, CamerasFailed, Candidate, Detection, DetectionRecorder, LiveConfig, LiveSignal,
                             NoLiveFeed, NoTurn, Recording, Still)
from ..cameras.source import CameraSource
from ..connections.model import Opened
from . import house_values
from .held_states import Follower, HeldStates, StateChange
from .homes import Homes, HomesUnavailable
from .house import House, HouseRejected, HouseUnavailable, PanTilt, Snapshot

NAME = "home_assistant"
OWNER = "cameras"


async def _house(opened: Opened) -> House | None:
    try:
        home = await services.get(Homes).of(opened.connection.household_id)
    except HomesUnavailable as e:
        raise CamerasFailed("unreachable") from e
    return None if home is None else home.house


class HaCameras(CameraSource):
    async def cameras(self, opened: Opened) -> tuple[Camera, ...]:
        house = await _house(opened)
        if house is None:
            return ()
        try:
            states = await house.states()
        except HouseUnavailable as e:
            raise CamerasFailed("unreachable") from e
        values = await house_values.read(opened.connection.household_id)
        return tuple(Camera(s.id, s.name, NAME, opened.connection.id, s.id in values.camera_turns) for s in states
                     if s.domain == "camera" and s.id in values.look_cameras)

    async def still(self, opened: Opened, camera: Camera) -> Still | None:
        house = await _house(opened)
        if house is None:
            raise CamerasFailed("unreachable")
        try:
            got = await house.snapshot(camera.id)
        except HouseUnavailable as e:
            raise CamerasFailed("unreachable") from e
        return None if got is None else Still(got.data, got.media_type, datetime.now(UTC))

    async def turn(self, opened: Opened, camera: Camera, right: int, up: int) -> None:
        values = await house_values.read(opened.connection.household_id)
        device = values.camera_turns.get(camera.id)
        if device is None:
            raise NoTurn("no_device")
        house = await _house(opened)
        if house is None:
            raise CamerasFailed("unreachable")
        if camera.id in values.inverted_pan:
            right = -right
        if camera.id in values.inverted_tilt:
            up = -up
        try:
            found = next((p for p in await house.pan_tilts() if p.device == device), None)
            if found is None:
                raise NoTurn("device_gone")
            await _press(house, found, right, up)
        except HouseRejected as e:
            raise CamerasFailed("refused") from e
        except HouseUnavailable as e:
            raise CamerasFailed("unreachable") from e

    async def recordings(self, opened: Opened, camera: Camera) -> tuple[Recording, ...]:
        house = await _house(opened)
        if house is None:
            return ()
        try:
            return tuple(Recording(e.id, camera.id, e.title) for e in await house.events(camera.id))
        except HouseUnavailable as e:
            raise CamerasFailed("unreachable") from e

    async def recording_still(self, opened: Opened, camera: Camera, recording_id: str) -> Still | None:
        house = await _house(opened)
        if house is None:
            raise CamerasFailed("unreachable")
        try:
            got = await house.event_picture(camera.id, recording_id)
        except HouseUnavailable as e:
            raise CamerasFailed("unreachable") from e
        if got is None:
            return None
        data, media_type = await asyncio.to_thread(_middle_frame, got.picture)
        return Still(data, media_type, None, got.title)

    async def follow(self, opened: Opened, record: DetectionRecorder) -> int:
        house = await _house(opened)
        if house is None:
            return 0
        listed = await self.cameras(opened)
        try:
            detectors = await house.detectors([c.id for c in listed])
            await services.get(HeldStates).follow(OWNER, opened.connection.household_id, detectors,
                                                  _heard(detectors, record))
        except (HouseUnavailable, HomesUnavailable) as e:
            raise CamerasFailed("unreachable") from e
        return len(detectors)

    async def stop(self, household_id: int) -> None:
        try:
            await services.get(HeldStates).follow(OWNER, household_id, (), _unheard)
        except (HouseUnavailable, HomesUnavailable) as e:
            raise CamerasFailed("unreachable") from e

    async def live_config(self, opened: Opened, camera: Camera) -> LiveConfig:
        house = await _live_house(opened)
        try:
            return await house.live_config(camera.id)
        except HouseRejected as e:
            raise NoLiveFeed from e
        except HouseUnavailable as e:
            raise CamerasFailed("unreachable") from e

    def live(self, opened: Opened, camera: Camera, offer: str) -> AbstractAsyncContextManager[AsyncIterator[LiveSignal]]:
        return self._live(opened, camera, offer)

    @asynccontextmanager
    async def _live(self, opened: Opened, camera: Camera, offer: str) -> AsyncGenerator[AsyncIterator[LiveSignal]]:
        house = await _live_house(opened)
        try:
            async with house.live_feed(camera.id, offer) as signals:
                yield signals
        except HouseRejected as e:
            raise NoLiveFeed from e
        except HouseUnavailable as e:
            raise CamerasFailed("unreachable") from e

    async def live_candidate(self, opened: Opened, camera: Camera, session_id: str, candidate: Candidate) -> None:
        house = await _live_house(opened)
        try:
            await house.live_candidate(camera.id, session_id, candidate)
        except HouseRejected as e:
            raise NoLiveFeed from e
        except HouseUnavailable as e:
            raise CamerasFailed("unreachable") from e


async def _press(house: House, device: PanTilt, right: int, up: int) -> None:
    """Press `device` by `right` and `up` in its own sense. Both axes are checked before either moves: an entity the house
    reports `unavailable` takes a press and does nothing. Raises NoTurn, CamerasFailed, HouseRejected, HouseUnavailable."""
    presses: list[tuple[str, str, int]] = []
    for axis, degrees in ((device.pan, right), (device.tilt, up)):
        if not degrees:
            continue
        if axis is None:
            raise NoTurn("no_axis")
        presses.append((axis.step, axis.plus if degrees > 0 else axis.minus, abs(degrees)))
    states = {s.id: s.state for s in await house.states()}
    if any(states.get(entity, "unavailable") == "unavailable" for step, button, _ in presses for entity in (step, button)):
        raise CamerasFailed("unreachable")
    for step, button, degrees in presses:
        await house.perform("number.set_value", (step,), {"value": degrees})
        await house.perform("button.press", (button,), {})


def _heard(detectors: Mapping[str, str], record: DetectionRecorder) -> Follower:
    """A detector's event entity changing state, as a detection: the entity's state is when its last event came, and its
    `event_type` attribute the detector's class. A change that states neither (the entity going unavailable) is no
    detection."""
    async def heard(change: StateChange) -> None:
        kind = change.attributes.get("event_type")
        camera = detectors.get(change.entity_id)
        try:
            at = datetime.fromisoformat(change.state).astimezone(UTC)
        except ValueError:
            return
        if camera is not None and isinstance(kind, str) and kind:
            await record(Detection(camera, kind, at))
    return heard


async def _unheard(change: StateChange) -> None:
    return None


def _middle_frame(preview: Snapshot) -> tuple[bytes, str]:
    """The middle frame of a preview (a single picture is its own middle) as a PNG. Raises CamerasFailed."""
    try:
        with Image.open(io.BytesIO(preview.data)) as animated:
            animated.seek(getattr(animated, "n_frames", 1) // 2)
            out = io.BytesIO()
            animated.convert("RGB").save(out, "PNG")
    except (UnidentifiedImageError, OSError, EOFError, Image.DecompressionBombError) as e:
        raise CamerasFailed("unrecognised") from e
    return out.getvalue(), "image/png"


async def _live_house(opened: Opened) -> House:
    house = await _house(opened)
    if house is None:
        raise CamerasFailed("unreachable")
    return house
