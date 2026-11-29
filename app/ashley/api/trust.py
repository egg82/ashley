"""What she may just do (`decisions.md`, "What she may just do is a setting kept per connection, over the floor"): the approvals
she asks for first, kept per connection, and a person's own for a call that goes through none. A signed-in person reads
and writes from a session of this site: nothing else reaches `TrustWriter`, so no tool, channel or model call changes it.

`GET`/`PUT /api/trust` are the signed-in person's own, for the kinds that go through no connection (reminders), and
`GET`/`PUT /api/connections/{id}/trust` a connection's, for the kinds its service serves; a connection the person cannot
see is 404 `not_found`. Each answers every kind it keeps with its label, the value in force and, where the code always
offers it first, `locked` and why. A PUT replaces the scope's whole choice and must carry the revision read, else 409
`version_conflict`; a kind that is not one, or is not kept there, or `act` on a locked kind, is 422 `TrustRefused` and
nothing is stored. A person's own connection is edited by that person alone. Anyone may add an approval to the
household's, which only makes her more careful; taking one off takes an admin or the person who added the connection,
else 403 `not_yours`.

One log line per write (the writer's `trust.changed`) and one per refusal (`trust.refused`: household, person, reason)."""

import logging
from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from .. import logs, services
from ..connections.connections import Connections, ConnectionsUnavailable
from ..connections.kinds import ConnectionKinds
from ..connections.model import Connection
from ..trust.kinds import Kinds, TrustRefused as Refused, load
from ..trust.scope import Scope
from ..trust.trust import StoredTrust, Trust, TrustUnavailable
from ..trust.trust_write import NotAllowed, TrustWriter, VersionConflict
from .models import ErrorResponse
from .person import Person
from .trust_models import TrustRefused, TrustRequest, TrustRow, TrustSettings

router = APIRouter()
log = logging.getLogger("ashley.api")
KINDS: Kinds = load()
_READ: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "`unauthorized`: no live session"},
    503: {"model": ErrorResponse, "description": "`unavailable`: the choices could not be read or written"}}
_CONNECTION_READ: dict[int | str, dict[str, Any]] = {
    **_READ, 404: {"model": ErrorResponse, "description": "`not_found`: no such connection, or none the signed-in "
                   "person can see"},
    422: {"model": ErrorResponse, "description": "an id outside its bounds gets FastAPI's own validation error, which "
          "is not this schema"}}
_WRITE: dict[int | str, dict[str, Any]] = {
    **_READ, 403: {"model": ErrorResponse, "description": "`forbidden`: the request came from another site"},
    409: {"model": ErrorResponse, "description": "`version_conflict`: the choices changed since the revision sent"},
    422: {"model": TrustRefused, "description": "a kind that is not one or not kept here, or `act` on a locked kind; "
          "nothing was stored. A body outside the request's schema gets FastAPI's own validation error, which is not "
          "this schema"}}
_CONNECTION_WRITE: dict[int | str, dict[str, Any]] = {
    **_WRITE, **_CONNECTION_READ, 403: {"model": ErrorResponse, "description": "`forbidden`: the request came from "
    "another site; `not_yours`: the write would take an approval off a household connection, which only an admin "
    "or the person who added it may"}}


def _unavailable() -> JSONResponse:
    return JSONResponse(status_code=503, content=ErrorResponse(
        code="unavailable", detail="these choices are unavailable right now; try again shortly").model_dump())


def _wire(stored: StoredTrust, connection_id: int | None, ports: frozenset[str] | None, may_loosen: bool) -> TrustSettings:
    values = KINDS.effective(stored.values)
    return TrustSettings(
        connection_id=connection_id, revision=stored.version, updated_at=stored.updated_at,
        rows=[TrustRow(kind=k.kind, label=k.label, value=values[k.kind], locked=k.floor,
                       can_loosen=k.floor is None and may_loosen,
                       shipped="offer" if k.floor is not None else k.default) for k in KINDS.kept_by(ports)])


def _refused(who: int, household: int, e: Refused) -> JSONResponse:
    logs.info(log, "trust.refused", household=household, person=who, reason=e.reason)
    return JSONResponse(status_code=422, content=TrustRefused(
        kind=e.kind, reason=e.reason, detail="that is not a choice this setting takes").model_dump())


def _conflict(who: int, household: int) -> JSONResponse:
    logs.info(log, "trust.refused", household=household, person=who, reason="version_conflict")
    return JSONResponse(status_code=409, content=ErrorResponse(
        code="version_conflict", detail="these choices changed since you opened them; reload and try again").model_dump())


@router.get("/api/trust", response_model=TrustSettings, responses=_READ)
async def read_trust(signed_in: Person) -> TrustSettings | JSONResponse:
    """200 `TrustSettings`; 401 `unauthorized`; 503 `unavailable`."""
    me = signed_in.person
    try:
        return _wire(await services.get(Trust).stored(Scope.of_person(me.household_id, me.id)), None, None, True)
    except TrustUnavailable:
        return _unavailable()


@router.put("/api/trust", response_model=TrustSettings, responses=_WRITE)
async def write_trust(signed_in: Person, body: TrustRequest) -> TrustSettings | JSONResponse:
    """200 `TrustSettings` as stored; 401 `unauthorized`; 403 `forbidden`; 409 `version_conflict`; 422
    `TrustRefused`; 503 `unavailable`."""
    me = signed_in.person
    try:
        stored = await services.get(TrustWriter).put(
            Scope.of_person(me.household_id, me.id), body.revision, {c.kind: c.value for c in body.picks}, by=me.id,
            ports=None, may_loosen=True)
    except Refused as e:
        return _refused(me.id, me.household_id, e)
    except VersionConflict:
        return _conflict(me.id, me.household_id)
    except TrustUnavailable:
        return _unavailable()
    return _wire(stored, None, None, True)


def _not_found() -> JSONResponse:
    return JSONResponse(status_code=404, content=ErrorResponse(
        code="not_found", detail="there is no such connection").model_dump())


async def _held(signed_in: Person, connection_id: int) -> tuple[Connection, frozenset[str]] | None:
    """The connection when the person sees it, with the ports of its kind. Raises ConnectionsUnavailable."""
    me = signed_in.person
    found = next((c for c in await services.get(Connections).of_household(me.household_id, me.id)
                  if c.id == connection_id), None)
    kind = None if found is None else services.get(ConnectionKinds).get(found.kind)
    return None if found is None or kind is None else (found, frozenset(kind.ports))


def _may_loosen(signed_in: Person, connection: Connection) -> bool:
    me = signed_in.person
    return me.admin or connection.person_id == me.id or connection.added_by == me.id


@router.get("/api/connections/{connection_id}/trust", response_model=TrustSettings, responses=_CONNECTION_READ)
async def read_connection_trust(signed_in: Person, connection_id: int) -> TrustSettings | JSONResponse:
    """200 `TrustSettings` of the connection; 401 `unauthorized`; 404 `not_found`; 503 `unavailable`."""
    me = signed_in.person
    try:
        held = await _held(signed_in, connection_id)
        if held is None:
            return _not_found()
        stored = await services.get(Trust).stored(Scope.of_connection(me.household_id, connection_id))
    except (TrustUnavailable, ConnectionsUnavailable):
        return _unavailable()
    return _wire(stored, connection_id, held[1], _may_loosen(signed_in, held[0]))


@router.put("/api/connections/{connection_id}/trust", response_model=TrustSettings, responses=_CONNECTION_WRITE)
async def write_connection_trust(signed_in: Person, connection_id: int, body: TrustRequest) -> TrustSettings | JSONResponse:
    """200 `TrustSettings` as stored; 401 `unauthorized`; 403 `forbidden` or `not_yours`; 404 `not_found`; 409
    `version_conflict`; 422 `TrustRefused`; 503 `unavailable`."""
    me = signed_in.person
    try:
        held = await _held(signed_in, connection_id)
        if held is None:
            return _not_found()
        may = _may_loosen(signed_in, held[0])
        stored = await services.get(TrustWriter).put(
            Scope.of_connection(me.household_id, connection_id), body.revision, {c.kind: c.value for c in body.picks},
            by=me.id, ports=held[1], may_loosen=may)
    except Refused as e:
        return _refused(me.id, me.household_id, e)
    except VersionConflict:
        return _conflict(me.id, me.household_id)
    except NotAllowed:
        logs.info(log, "trust.refused", household=me.household_id, person=me.id, reason="not_yours")
        return JSONResponse(status_code=403, content=ErrorResponse(
            code="not_yours", detail="only an admin or the person who added this connection can take an approval "
            "off it").model_dump())
    except (TrustUnavailable, ConnectionsUnavailable):
        return _unavailable()
    return _wire(stored, connection_id, held[1], may)
