"""The kiosk, a channel adapter for a shared screen (the hallway tablet) signed in as a device (`kiosk_device`). It
shows shared things only: its own conversation, on the device's thread `device:<id>` as `POST /api/messages` uses (with
no card of a person's beside her words), a
glance (`channels.kiosk.glance`), what she did lately that the household may read (`GET /api/kiosk/board`), its layout (`GET /api/kiosk/layout`, the device's screen bench) and the touch controls of that screen's `controls` piece, carried out by code (`channels.kiosk.controls`), a move of a piece
made at the screen (`POST /api/kiosk/layout/moves`, `By.device`), and what changed
on its screen, as Server-Sent Events like `GET /api/live` but seen as the device: the household's shared events and its
own thread's turns, never one on a person's channel (`ashley.live.events.shown_to`).

A message is the device's: channel `web`, the device's audience and place, shared, so presence names the speaker as on
any shared device; in text, since it is read on a screen. A reply that only says she will check comes back at once
(`follows`); the answer is stored as her turn and announced to the device's screen on `GET /api/kiosk/live`, not queued
in the `Outbox`, whose `device:` replies belong to the satellites singleton, which takes every one of them.

Logs `kiosk.paired` with the device id when a screen pairs; never the token or what was said."""

import asyncio
import logging
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Request, Response
from fastapi.responses import JSONResponse

from .. import logs, services
from ..channels.kiosk import controls
from ..channels.kiosk.controls import Control, lights_on
from ..channels.kiosk.screen_controls_of import controls_piece
from ..channels.kiosk.glance import glance, shared_list
from ..channels.model import Device, Inbound
from ..live.events import DeviceViewer
from ..live.live import load as live_config
from ..live.screens import Screens, ScreensUnavailable
from ..senses.outside_record import OutsideRecord, OutsideRecordUnavailable
from ..workshop.commands import KEEP, Move
from ..workshop.model import AT_SCREEN, Piece, Place
from ..workshop.workshop import ScreenNotFound, ScreenView, Workshop, WorkshopUnavailable
from . import chat
from .chat_models import KioskMessage
from .live import EventStream, stream_to
from .kiosk_board_models import KioskBoard, KioskBoardRow
from .kiosk_device import Kiosk, counted, device_for, pair, same_site_write
from .kiosk_glance_models import KioskEvent, KioskGlance, list_of, weather_of
from .kiosk_layout_models import KioskLayout, KioskMove, KioskPiece
from .models import (ChatConversation, ChatConversationTurn, ChatReply, ChatRequest, ErrorResponse, KioskControl,
                     KioskControlDone, KioskControls, KioskDevice, KioskPairRequest)
from .live_models import LiveEvent, ScreenVisibility
from .screens import unavailable
from .workshop_models import CommandRefused

router = APIRouter()
log = logging.getLogger("ashley.api.kiosk")
_LIVE = live_config()
_SHARED_CARDS = frozenset({"printer", "web"})
"""The kinds of card that are nobody's: every other names a person's own record."""
_PAIRED: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "`unauthorized`: not paired, a revoked device, or from the public "
          "internet"},
    503: {"model": ErrorResponse, "description": "`unavailable`: a system it needs could not be reached"}}
_WRITE: dict[int | str, dict[str, Any]] = {
    **_PAIRED, 403: {"model": ErrorResponse, "description": "`forbidden`: from another site, or not JSON"}}
_ACTS: dict[int | str, dict[str, Any]] = {
    **_WRITE, 429: {"model": ErrorResponse, "description": "`rate_limited`: the device is over its rate"}}


def thread_of(device: Device) -> str:
    return f"device:{device.id}"


def inbound_from(device: Device, body: ChatRequest) -> Inbound:
    """The message as the turn loop takes it: the device's thread, kind, audience and place; shared, in text; tagged
    `said_aloud` when it is a `KioskMessage` that says so."""
    return Inbound(household_id=device.household_id, thread=thread_of(device), text=body.text, kind=device.kind,
                   medium="text", audience=device.audience, speaker_id=None, shared=True, place=device.place,
                   channel="web", remembers=device.remembers, later=True, later_by="turn",
                   device_id=device.id, taint=None, said_aloud=isinstance(body, KioskMessage) and body.said_aloud)


def _unavailable() -> JSONResponse:
    return JSONResponse(status_code=503, content=ErrorResponse(
        code="unavailable", detail="the controls are unavailable right now; try again shortly").model_dump())


def _device(device: Device) -> KioskDevice:
    return KioskDevice(id=device.id, name=device.name, place=device.place, card_s=_LIVE.card_s)


@router.post("/api/kiosk/session", response_model=KioskDevice, responses={
    **_WRITE, 422: {"model": ErrorResponse, "description": "a body outside `KioskPairRequest` gets FastAPI's own "
                    "validation error, which is not this schema"}})
async def kiosk_pair(request: Request, response: Response, body: KioskPairRequest,
                     _: Annotated[None, Depends(same_site_write)]) -> KioskDevice:
    """200 `KioskDevice`, and the kiosk cookie set; 401 `unauthorized` for a token that signs in no device or a request
    from the public internet; 403 `forbidden`; 422 FastAPI's validation error; 503 `unavailable`."""
    device = await device_for(request, body.token)
    pair(response, body.token)
    logs.info(log, "kiosk.paired", device=device.id)
    return _device(device)


@router.get("/api/kiosk/device", response_model=KioskDevice, responses=_PAIRED)
async def kiosk_device(device: Kiosk) -> KioskDevice:
    """200 `KioskDevice`; 401 `unauthorized`, which the page answers with its pairing form; 503 `unavailable`."""
    return _device(device)


@router.get("/api/kiosk/conversation", response_model=ChatConversation, responses=_PAIRED)
async def kiosk_conversation(device: Kiosk, request: Request) -> ChatConversation | JSONResponse:
    """200 `ChatConversation`, the open one on the device's thread, each turn's `brought_up` holding only `printer` and
    `web` cards and its `searched` and `unmeasured_figures` empty: the rest is a person's, and a shared screen is never sent it; 401
    `unauthorized`; 503 `unavailable`."""
    read = await chat.conversation_on(device.household_id, thread_of(device), request)
    if isinstance(read, JSONResponse):
        return read
    return read.model_copy(update={"turns": [_shared(turn) for turn in read.turns]})


def _shared(turn: ChatConversationTurn) -> ChatConversationTurn:
    return turn.model_copy(update={"brought_up": [card for card in turn.brought_up if card.kind in _SHARED_CARDS],
                                   "searched": [], "unmeasured_figures": []})


@router.post("/api/kiosk/messages", response_model=ChatReply, responses={
    **_ACTS, 422: {"model": ErrorResponse, "description": "`refused`; a body outside `KioskMessage` gets FastAPI's "
                   "own validation error instead, which is not this schema"}})
async def kiosk_send(device: Kiosk, body: KioskMessage) -> ChatReply | JSONResponse:
    """200 `ChatReply` (`follows` false); 401 `unauthorized`; 403 `forbidden`; 422 `refused`, or FastAPI's validation
    error; 429 `rate_limited`; 503 `unavailable`."""
    await counted(device)
    return await chat.answer(inbound_from(device, body))


@router.get("/api/kiosk/live", response_class=EventStream, response_model=None, responses={
    **_PAIRED, 200: {"model": LiveEvent, "description": "A stream of `LiveEvent`, one per `data:` line",
                     "content": {"text/event-stream": {"schema": {"$ref": "#/components/schemas/LiveEvent"}}}},
    422: {"description": "FastAPI's validation error: a `screen` that is not a UUID"}})
async def kiosk_live(device: Kiosk, screen: UUID | None = None) -> Response:
    """200 a stream of `LiveEvent` for the device; 401 `unauthorized`; 503 `unavailable`: no live feed, so the page
    reads for itself. `screen` is as for `GET /api/live`."""
    return stream_to(DeviceViewer(device.household_id, device.id), screen, device=device.id)


@router.post("/api/kiosk/screen", status_code=204, response_class=Response, responses={
    **_WRITE, 422: {"description": "FastAPI's validation error: a body outside `ScreenVisibility`"}})
async def kiosk_screen(device: Kiosk, body: ScreenVisibility) -> Response:
    """204, the device's screen that opened its feed under `body.screen` is in the foreground or not (as
    `POST /api/screens/visibility`); 401 `unauthorized`; 403 `forbidden`; 422 FastAPI's validation error; 503
    `unavailable`."""
    try:
        await services.get(Screens).device_visible(device.id, str(body.screen), body.visible)
    except ScreensUnavailable:
        return unavailable()
    logs.info(log, "screens.visibility", device=device.id, visible=body.visible)
    return Response(status_code=204)


@router.get("/api/kiosk/glance", response_model=KioskGlance, responses=_PAIRED)
async def kiosk_glance(device: Kiosk) -> KioskGlance:
    """200 `KioskGlance`; 401 `unauthorized`; 503 `unavailable`."""
    seen, listing = await asyncio.gather(glance(device.household_id), shared_list(device.household_id))
    agenda = seen.calendar
    return KioskGlance(home=None if seen.home is None else list(seen.home),
                       not_connected=["reminders"] if agenda != "not_connected" else ["calendar", "reminders"],
                       locale=seen.locale, clock=seen.clock,
                       weather=weather_of(seen.weather), weather_connected=seen.weather != "not_connected",
                       shared_list=list_of(listing), shared_list_state=listing if isinstance(listing, str) else "shown",
                       calendar=None if isinstance(agenda, str) else [KioskEvent(title=e.title, day=e.day, time=e.at, until_time=e.until_time) for e in agenda])


@router.get("/api/kiosk/board", response_model=KioskBoard, responses=_PAIRED)
async def kiosk_board(device: Kiosk) -> KioskBoard | JSONResponse:
    """200 `KioskBoard`, at most `live.json`'s `board_rows` of the household's shared rows; 401 `unauthorized`; 503
    `unavailable`, never an empty board, when the record cannot be read. Not counted against the device's rate."""
    try:
        found = await services.get(OutsideRecord).of_household(device.household_id, _LIVE.board_rows)
    except OutsideRecordUnavailable:
        return JSONResponse(status_code=503, content=ErrorResponse(
            code="unavailable", detail="what was done cannot be read right now; try again shortly").model_dump())
    return KioskBoard(lately=[KioskBoardRow(id=a.id, summary=a.summary, at=a.at, undone_how=a.undone) for a in found])


@router.get("/api/kiosk/layout", response_model=KioskLayout, responses=_PAIRED)
async def kiosk_layout(device: Kiosk) -> KioskLayout | JSONResponse:
    """200 `KioskLayout`, the device's screen as she has laid it out, read now; 401 `unauthorized`; 503 `unavailable`.
    Not counted against the device's rate."""
    try:
        view = await services.get(Workshop).screen(device.household_id, device.id)
    except ScreenNotFound:
        return _unpaired()
    except WorkshopUnavailable:
        return _unavailable()
    return _layout(view)


@router.post("/api/kiosk/layout/moves", response_model=KioskLayout, responses={
    **_ACTS, 409: {"model": CommandRefused, "description": "`refused`, with the reason; logged as the screen's next seq"},
    422: {"description": "FastAPI's validation error: a body outside `KioskMove`"}})
async def kiosk_move(device: Kiosk, body: KioskMove) -> KioskLayout | JSONResponse:
    """200 `KioskLayout` after the move; 401 `unauthorized`; 403 `forbidden`; 409 `CommandRefused`; 422 FastAPI's
    validation error; 429 `rate_limited`; 503 `unavailable`."""
    await counted(device)
    move = Move(AT_SCREEN, body.piece_id, Place(body.order, body.size), KEEP if body.pinned is None else body.pinned)
    try:
        workshop = services.get(Workshop)
        applied = await workshop.apply_screen(device.household_id, device.id, move)
        if applied.outcome != "accepted":
            return JSONResponse(status_code=409, content=CommandRefused(
                code="refused", reason=applied.outcome, seq=applied.seq, detail="the screen refused that move"
            ).model_dump())
        return _layout(await workshop.screen(device.household_id, device.id))
    except ScreenNotFound:
        return _unpaired()
    except WorkshopUnavailable:
        return _unavailable()


def _layout(view: ScreenView) -> KioskLayout:
    return KioskLayout(laid_out=view.laid_out, seq=view.seq, arrange_idle_s=_LIVE.arrange_idle_s,
                       placed=[_placed(p, view) for p in view.pieces])


def _placed(piece: Piece, view: ScreenView) -> KioskPiece:
    """A piece of a screen, which always has its size (only a bench's pieces have none)."""
    if piece.place.size is None:
        raise ValueError(f"screen piece {piece.id} has no size")
    return KioskPiece(id=piece.id, kind=piece.kind, order=piece.place.order, size=piece.place.size,
                      pinned=piece.place.held, pinned_here=piece.id in view.pinned_here)


async def _controls_of(device: Device) -> tuple[Control, ...] | JSONResponse:
    """The buttons of the device's screen, read now: none when it has no controls piece. 401 as `kiosk_layout`, 503."""
    try:
        piece = controls_piece(await services.get(Workshop).screen(device.household_id, device.id))
    except ScreenNotFound:
        return _unpaired()
    except WorkshopUnavailable:
        return _unavailable()
    return () if piece is None else piece[2]


def _unpaired() -> JSONResponse:
    return JSONResponse(status_code=401, content=ErrorResponse(
        code="unauthorized", detail="pair this screen with a device token").model_dump())


@router.get("/api/kiosk/controls", response_model=KioskControls, responses=_PAIRED)
async def kiosk_controls(device: Kiosk) -> KioskControls | JSONResponse:
    """200 `KioskControls`, the buttons of the device's screen's controls piece, read now, each toggle with whether its
    light is on; 401 `unauthorized`; 503 `unavailable`."""
    found = await _controls_of(device)
    if isinstance(found, JSONResponse):
        return found
    lit = await lights_on(device.household_id, (c.entity_id for c in found if c.action == "light.toggle"))
    return KioskControls(controls=[
        KioskControl(name=c.id, label=c.label, on=lit.get(c.entity_id) if c.action == "light.toggle" else None)
        for c in found])


@router.post("/api/kiosk/controls/{name}", response_model=KioskControlDone, responses={
    **_ACTS, 404: {"model": ErrorResponse, "description": "`not_found`: no control has that name"},
    422: {"model": ErrorResponse, "description": "a name outside `[a-z0-9-]{1,40}` gets FastAPI's own validation "
          "error, which is not this schema"}})
async def kiosk_control(device: Kiosk,
                        name: Annotated[str, Path(pattern=r"^[a-z0-9-]{1,40}$")]) -> KioskControlDone | JSONResponse:
    """200 `KioskControlDone`; 401 `unauthorized`; 403 `forbidden`; 404 `not_found`; 422 FastAPI's validation error;
    429 `rate_limited`; 503 `unavailable`."""
    listed = await _controls_of(device)
    if isinstance(listed, JSONResponse):
        return listed
    found = next((c for c in listed if c.id == name), None)
    if found is None:
        return JSONResponse(status_code=404, content=ErrorResponse(code="not_found", detail="no such control")
                            .model_dump())
    await counted(device)
    return KioskControlDone(done=await controls.run(found, device.id, device.household_id))
