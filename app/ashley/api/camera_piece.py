"""A camera on a project (a `camera` piece, `ashley.workshop.camera_piece`), for the bench's own person: what it shows now
and, for a live feed, the relay of the page's WebRTC signalling, as a screen's feed is relayed (`api.screen_feed`). The
camera is read from the stored piece, so a page never names one, and whether it may be shown is asked on every request and
again while a feed is open (`channels.camera_piece`). `GET /api/cameras` lists those a person may put on a project.
Nothing is kept: no frame, offer, answer or candidate is stored or logged."""

import base64
import logging
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse

from .. import logs, services
from ..channels import camera_piece
from ..live.live import load as live_config
from ..workshop.camera_piece import CameraRef, reference_of
from ..workshop.model import Owner
from ..workshop.workshop import BenchNotFound, Workshop, WorkshopError
from .benches import BENCH_ERRORS, not_found, owner_of, unavailable
from .camera_piece_models import CameraCandidate, CameraOffer, CameraShown, HouseCamera, HouseCameras
from .live import EventStream
from .models import ErrorResponse
from .person import Person
from .screen_feed import STREAMED, relayed
from .screen_feed_models import FeedSignal

router = APIRouter()
CONFIG = live_config()
log = logging.getLogger("ashley.api")
_ERRORS: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "`unauthorized`: no live session"}, **BENCH_ERRORS,
    404: {"model": ErrorResponse, "description": "`not_found`: no camera piece of this person's has that id, or (offer "
                                                 "and candidate) its camera may not be shown or gives no live feed"},
    503: {"model": ErrorResponse, "description": "`unavailable`: the bench or the camera's service cannot be reached"}}
_WRITE_ERRORS: dict[int | str, dict[str, Any]] = {
    **_ERRORS, 403: {"model": ErrorResponse, "description": "`forbidden`: the request came from another site or was not JSON"}}
_PIECE = "/api/benches/{bench_id}/pieces/{piece_id}/camera"


class _NotThere(Exception):
    """The person has no camera piece by those ids."""


async def _reference(owner: Owner, bench_id: int, piece_id: int) -> CameraRef:
    """The camera the stored piece names. Raises _NotThere, WorkshopError."""
    try:
        view = await services.get(Workshop).read(owner, bench_id)
    except BenchNotFound as e:
        raise _NotThere from e
    piece = next((p for p in (*view.pieces, *view.shelf) if p.id == piece_id and p.kind == "camera"), None)
    found = None if piece is None else reference_of(piece.text.body)
    if found is None:
        raise _NotThere
    return found


def _refused(e: camera_piece.FeedRefused) -> JSONResponse:
    return unavailable() if e.reason == "unavailable" else not_found()


@router.get(_PIECE, response_model=CameraShown, responses=_ERRORS)
async def piece_camera(signed_in: Person, bench_id: int, piece_id: int, response: Response) -> CameraShown | JSONResponse:
    """200 `CameraShown`, whatever the camera's service answered; 401 `unauthorized`; 404 `not_found`; 503
    `unavailable`."""
    owner = owner_of(signed_in)
    try:
        ref = await _reference(owner, bench_id, piece_id)
    except _NotThere:
        return not_found()
    except WorkshopError:
        return unavailable()
    got = await camera_piece.shown(owner.household_id, ref.camera, ref.connection)
    response.headers["Cache-Control"] = "no-store"
    again = CONFIG.piece_still_s if got.state == "still" else CONFIG.piece_check_s
    still = got.still
    picture = None if still is None else f"data:{still.media_type};base64,{base64.b64encode(still.data).decode()}"
    logs.info(log, "camera.piece", person=owner.person_id, bench=bench_id, piece=piece_id, state=got.state)
    return CameraShown.model_validate({"state": got.state, "title": got.title, "picture": picture,
                                       "taken": None if still is None else still.taken, "again_ms": int(again * 1000),
                                       **got.config})


@asynccontextmanager
async def _relay(owner: Owner, ref: CameraRef, offer: str) -> AsyncGenerator[tuple[float, AsyncIterator[dict[str, object]]]]:
    async with camera_piece.relay(owner.household_id, ref.camera, ref.connection, offer) as signals:
        yield CONFIG.stream_s, camera_piece.checked(owner.household_id, ref.camera, ref.connection, signals,
                                                    CONFIG.piece_check_s)


@router.post(_PIECE + "/offer", response_class=EventStream, response_model=None, responses={
    **_WRITE_ERRORS, 200: {"model": FeedSignal, "description": "A stream of `FeedSignal`, one per `data:` line",
                           "content": {"text/event-stream": {"schema": {"$ref": "#/components/schemas/FeedSignal"}}}}})
async def piece_camera_offer(signed_in: Person, bench_id: int, piece_id: int, body: CameraOffer) -> Response:
    """200 a stream of `FeedSignal`, open while the page holds it, at most `stream_s`, and ended with an `error` signal
    when the camera may no longer be shown; 401 `unauthorized`; 403 `forbidden`; 404 `not_found`; 503 `unavailable`."""
    owner = owner_of(signed_in)
    try:
        ref = await _reference(owner, bench_id, piece_id)
        await camera_piece.check(owner.household_id, ref.camera, ref.connection)
    except _NotThere:
        return not_found()
    except camera_piece.FeedRefused as e:
        return _refused(e)
    except WorkshopError:
        return unavailable()
    ids = {"person": signed_in.person.id, "bench": bench_id, "piece": piece_id}
    return EventStream(relayed(lambda: _relay(owner, ref, body.offer), (camera_piece.FeedRefused,), "camera.piece_feed", ids),
                       headers=STREAMED)


@router.post(_PIECE + "/candidate", status_code=204, response_class=Response, responses=_WRITE_ERRORS)
async def piece_camera_candidate(signed_in: Person, bench_id: int, piece_id: int, body: CameraCandidate) -> Response:
    """204, the candidate handed to the camera's service; 401 `unauthorized`; 403 `forbidden`; 404 `not_found`; 503
    `unavailable`."""
    owner = owner_of(signed_in)
    try:
        ref = await _reference(owner, bench_id, piece_id)
        await camera_piece.candidate(owner.household_id, ref.camera, ref.connection, body.session_id, body.candidate,
                                     body.sdp_mid, body.sdp_m_line_index, body.username_fragment)
    except _NotThere:
        return not_found()
    except camera_piece.FeedRefused as e:
        return _refused(e)
    except WorkshopError:
        return unavailable()
    return Response(status_code=204)


@router.get("/api/cameras", response_model=HouseCameras, responses={k: v for k, v in _ERRORS.items() if k in (401, 503)})
async def house_cameras(signed_in: Person) -> HouseCameras | JSONResponse:
    """200 `HouseCameras`, the cameras that may be put on a project (none with no camera source); 401 `unauthorized`; 503
    `unavailable`."""
    try:
        cameras, unread = await camera_piece.roster(signed_in.person.household_id)
    except camera_piece.FeedRefused:
        return unavailable()
    return HouseCameras(cameras=[HouseCamera(connection=c.connection_id, camera=c.id, title=c.title) for c in cameras],
                        unread=unread)
