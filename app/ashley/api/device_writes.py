"""Changing the household's devices: `POST /api/devices` adds one and answers its token once, `DELETE /api/devices/{id}`
revokes one (admin), `GET` and `PUT /api/devices/{id}/satellite` read and set where a spoken device is reached and where
its reply plays (admin), `PUT /api/devices/{id}/takes-controls` says whether a text screen shows touch controls. Each
calls the writer `python -m ashley.channels.devices` calls. A device of another household or a revoked one is 404.

Admin-only routes take `Admin` (`admin_gate`). One log line per change with ids and a count; never a token, host or
speaker."""

import logging
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path
from fastapi.responses import JSONResponse, Response

from .. import logs, services
from ..channels.devices import Devices, DevicesUnavailable
from ..channels.model import Capability, Listed
from .admin_gate import ADMIN_ONLY, Admin
from .device_write_models import (AddDeviceRequest, AddedDevice, ControlsCapability, SatelliteRequest,
                                  SatelliteSettings)
from .devices import wire
from .models import ErrorResponse, ListedDevice
from .person import Person

router = APIRouter()
log = logging.getLogger("ashley.api")
_BASE: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "`unauthorized`: no live session"},
    404: {"model": ErrorResponse, "description": "`not_found`: the household has no such device"},
    422: {"model": ErrorResponse, "description": "a body or id outside its bounds gets FastAPI's own validation error, "
          "which is not this schema"},
    503: {"model": ErrorResponse, "description": "`unavailable`: the database could not be reached"}}
_WRITE: dict[int | str, dict[str, Any]] = {
    **_BASE, 403: {"model": ErrorResponse, "description": "`forbidden`: the request came from another site"}}
_ADMIN: dict[int | str, dict[str, Any]] = {**_BASE, **ADMIN_ONLY}
_REFUSED: dict[int | str, dict[str, Any]] = {
    409: {"model": ErrorResponse, "description": "`refused`: the device cannot be that kind"}}
DeviceId = Annotated[int, Path(ge=1)]


def _error(status: int, code: Literal["not_found", "unavailable", "refused"], detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content=ErrorResponse(code=code, detail=detail).model_dump())


def _unavailable() -> JSONResponse:
    return _error(503, "unavailable", "devices are unavailable right now; try again shortly")


def _no_such() -> JSONResponse:
    return _error(404, "not_found", "the household has no such device")


async def _listed(household_id: int, device_id: int) -> Listed | None:
    """The household's unrevoked device `device_id`. Raises DevicesUnavailable."""
    return next((d for d in await services.get(Devices).of_household(household_id) if d.device.id == device_id), None)


@router.post("/api/devices", status_code=201, response_model=AddedDevice, responses={**_WRITE})
async def add_device(signed_in: Person, body: AddDeviceRequest) -> AddedDevice | JSONResponse:
    """201 `AddedDevice`, the token shown once; 401 `unauthorized`; 403 `forbidden`; 422 FastAPI's validation error; 503
    `unavailable`."""
    person = signed_in.person
    capabilities: frozenset[Capability] = frozenset(["controls"]) if body.takes_controls else frozenset()
    try:
        device, token = await services.get(Devices).add(person.household_id, body.name, body.place, body.audience,
                                                        body.medium, body.kind, body.remembered, capabilities)
    except DevicesUnavailable:
        logs.warning(log, "devices.add_unavailable", household=person.household_id)
        return _unavailable()
    logs.info(log, "devices.add", household=person.household_id, person=person.id, device=device.id)
    return JSONResponse(status_code=201, headers={"Cache-Control": "no-store"},
                        content=AddedDevice(listed=wire(Listed(device, "other", capabilities)), token=token).model_dump())


@router.delete("/api/devices/{device_id}", status_code=204, responses=_ADMIN)
async def revoke_device(signed_in: Admin, device_id: DeviceId) -> Response:
    """204, revoked: its token signs in nothing from now on; 401 `unauthorized`; 403 `admin_only` or `forbidden`; 404
    `not_found`; 422 FastAPI's validation error; 503 `unavailable`."""
    person = signed_in.person
    try:
        if await _listed(person.household_id, device_id) is None or not await services.get(Devices).revoke(device_id):
            return _no_such()
    except DevicesUnavailable:
        return _unavailable()
    logs.info(log, "devices.revoke", household=person.household_id, person=person.id, device=device_id)
    return Response(status_code=204)


@router.get("/api/devices/{device_id}/satellite", response_model=SatelliteSettings, responses=_ADMIN)
async def read_satellite(signed_in: Admin, device_id: DeviceId) -> SatelliteSettings | JSONResponse:
    """200 `SatelliteSettings`, both null for a device that has no host yet; 401 `unauthorized`; 403 `admin_only`; 404
    `not_found`; 422 FastAPI's validation error; 503 `unavailable`."""
    household = signed_in.person.household_id
    try:
        if await _listed(household, device_id) is None:
            return _no_such()
        mine = next((s for s in await services.get(Devices).satellites() if s.device.id == device_id), None)
    except DevicesUnavailable:
        return _unavailable()
    return SatelliteSettings(host=mine.host if mine else None, room_speaker=mine.room_speaker if mine else None)


@router.put("/api/devices/{device_id}/satellite", response_model=SatelliteSettings, responses={**_ADMIN, **_REFUSED})
async def put_satellite(signed_in: Admin, device_id: DeviceId, body: SatelliteRequest) -> SatelliteSettings | JSONResponse:
    """200 `SatelliteSettings` as stored; 401 `unauthorized`; 403 `admin_only` or `forbidden`; 404 `not_found`; 409
    `refused` for a device that takes controls; 422 FastAPI's validation error; 503 `unavailable`."""
    person = signed_in.person
    try:
        found = await _listed(person.household_id, device_id)
        if found is None:
            return _no_such()
        if found.device.medium != "spoken" or found.form in ("discord_server", "house"):
            return _error(409, "refused", "only a spoken device can be a satellite")
        await services.get(Devices).set_satellite(device_id, body.host, body.room_speaker)
    except DevicesUnavailable:
        return _unavailable()
    logs.info(log, "devices.satellite", household=person.household_id, person=person.id, device=device_id,
              room_speaker=body.room_speaker is not None)
    return SatelliteSettings(host=body.host, room_speaker=body.room_speaker)


@router.put("/api/devices/{device_id}/takes-controls", response_model=ListedDevice, responses={**_WRITE, **_REFUSED})
async def put_takes_controls(signed_in: Person, device_id: DeviceId, body: ControlsCapability) -> ListedDevice | JSONResponse:
    """200 the device as it is now; 401 `unauthorized`; 403 `forbidden`; 404 `not_found`; 409 `refused` for a device that is
    not a plain text screen; 422 FastAPI's validation error; 503 `unavailable`."""
    person = signed_in.person
    try:
        found = await _listed(person.household_id, device_id)
        if found is None:
            return _no_such()
        if found.device.medium != "text" or found.form != "other":
            return _error(409, "refused", "only a text screen takes controls")
        await services.get(Devices).set_controls(device_id, body.takes)
    except DevicesUnavailable:
        return _unavailable()
    logs.info(log, "devices.controls", household=person.household_id, person=person.id, device=device_id, takes=body.takes)
    return wire(Listed(found.device, found.form, frozenset(["controls"]) if body.takes else frozenset()))
