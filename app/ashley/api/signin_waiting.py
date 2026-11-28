"""The sign-ins waiting to be let in: accounts the provider vouched for that no person has (`ashley.api.signin` refuses
them and records them). `GET /api/signins/waiting` lists them for any person of the household, most recently tried
first; `?include_dismissed=true` adds the ones an admin dismissed, for an admin only. Each is named by `signin_id`, the 12-hex
hash prefix its refusal's log line carries; its sub is never served.

For an admin only: `POST /api/signins/waiting/{signin_id}/map` maps one to a person of the admin's household, or to a new
person, and answers that `Person`; `PUT /api/signins/waiting/{signin_id}/dismissed` says it is not the household's, or brings
it back (204). Both call the writers `python -m ashley.people add-account` and `add-person` and `python -m ashley.signin`
use. An account nobody has waiting under that id, a mapped one or another household's person is 404.

One log line per change (the writer's `signin.unmapped_mapped`, `_dismissed` or `_restored`, with the hash prefix and
ids); never a sub, username or name."""

import logging
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path
from fastapi.responses import JSONResponse, Response

from .. import services
from ..signin.sessions import SessionsUnavailable
from ..signin.unmapped import Unmapped
from .admin_gate import ADMIN_ONLY, Admin, refused
from .models import ErrorResponse
from .people_models import Person as WirePerson, wire_person
from .person import Person
from .signin_waiting_models import DismissRequest, MapRequest, WaitingResponse, WaitingSignin

router = APIRouter()
log = logging.getLogger("ashley.api")
_READ: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "`unauthorized`: no live session"},
    503: {"model": ErrorResponse, "description": "`unavailable`: the database could not be reached"}}
_INVALID: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorResponse, "description": "a body, query or id outside its schema gets FastAPI's own validation "
          "error, which is not this schema"}}
_ADMIN: dict[int | str, dict[str, Any]] = {
    **_READ, **ADMIN_ONLY, **_INVALID,
    404: {"model": ErrorResponse, "description": "`not_found`: no sign-in is waiting under that id, or the household has "
          "no such person"}}
RefusedId = Annotated[str, Path(pattern=r"^[0-9a-f]{12}$")]


def _error(status: int, code: Literal["not_found", "unavailable"], detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content=ErrorResponse(code=code, detail=detail).model_dump())


def _unavailable() -> JSONResponse:
    return _error(503, "unavailable", "sign-ins are unavailable right now; try again shortly")


def _gone() -> JSONResponse:
    return _error(404, "not_found", "no sign-in is waiting under that id")


@router.get("/api/signins/waiting", response_model=WaitingResponse, responses={
    **_READ, **ADMIN_ONLY, **_INVALID})
async def list_waiting(signed_in: Person, include_dismissed: bool = False) -> WaitingResponse | JSONResponse:
    """200 `WaitingResponse`; 401 `unauthorized`; 403 `admin_only` for `include_dismissed` by a person who is not an
    admin; 503 `unavailable`."""
    if include_dismissed and not signed_in.person.admin:
        return refused(signed_in, "dismissed sign-ins")
    try:
        found = await services.get(Unmapped).waiting(include_dismissed)
    except SessionsUnavailable:
        return _unavailable()
    return WaitingResponse(signins=[WaitingSignin(signin_id=r.id, username=r.username, last_tried_at=r.last_tried,
                                                  dismissed=r.dismissed) for r in found])


@router.post("/api/signins/waiting/{signin_id}/map", response_model=WirePerson, responses=_ADMIN)
async def map_waiting(signed_in: Admin, signin_id: RefusedId, body: MapRequest) -> WirePerson | JSONResponse:
    """200 `Person` the sign-in now signs in as; 401 `unauthorized`; 403 `admin_only` or `forbidden`; 404 `not_found`;
    422 FastAPI's validation error, including a body naming both a person and a name or neither; 503 `unavailable`."""
    me = signed_in.person
    try:
        mapped = await services.get(Unmapped).map_to(signin_id, me.household_id, body.person_id, body.name, me.id)
    except SessionsUnavailable:
        return _unavailable()
    return _gone() if mapped is None else wire_person(mapped)


@router.put("/api/signins/waiting/{signin_id}/dismissed", status_code=204, responses=_ADMIN)
async def put_dismissed(signed_in: Admin, signin_id: RefusedId, body: DismissRequest) -> Response:
    """204, the sign-in is now as asked; 401 `unauthorized`; 403 `admin_only` or `forbidden`; 404 `not_found`; 422
    FastAPI's validation error; 503 `unavailable`."""
    try:
        found = await services.get(Unmapped).dismiss(signin_id, body.dismissed, signed_in.person.id)
    except SessionsUnavailable:
        return _unavailable()
    return Response(status_code=204) if found else _gone()
