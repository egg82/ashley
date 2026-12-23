"""The people of the signed-in person's household, and who of them is an admin (`decisions.md`, "An admin changes what
the deployment shares"). The household is always the session's, so no route names or reaches another's people.

`GET /api/people` lists them, for any person of the household, and says who decides who is an admin (`admins_from`).
`POST /api/people` adds a person to the admin's household (201 `Person`, never an admin), for an admin only.
`PUT /api/people/{person_id}/admin` grants or revokes admin, for an admin only (403 `admin_only` for anyone else);
revoking the last admin is 409 `last_admin`, and while the provider's group decides (`ADMIN_GROUP` set) every grant
and revoke is 409 `admins_from_provider`; either way nothing changes. A person of another household is 404, as one that
does not exist. Only these routes, sign-in and the wiring reach `Admins`.

`DELETE /api/people/{person_id}` removes a person from the admin's household and ends what is running for them
(`ashley.people.removal`): their open pages close on both sites, and the pieces of their cancelled bench jobs say so.
`POST /api/people/{person_id}/restore` puts them back, 409 `expired` once `removed_keep_days` has passed. An admin only,
and never of themselves (409 `yourself`).

Two reads for an admin, which change nothing and log nothing (`ashley.people.removal_reads`):
`GET /api/people/{person_id}/removal` says what removing a person would touch, in counts, and `GET /api/people/removed`
lists who is removed.

One log line per change (the writer's `people.person_added`, `people.person_removed`, `people.person_restored`,
`people.admin_granted` or `people.admin_revoked`, with person ids; never a name) and one per refusal."""

import logging
from typing import Any, Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from .. import logs, services
from ..channels.bench_job import settle
from ..errands.bench_jobs import JobsUnavailable
from ..live.events import PersonRemoved, Shown
from ..live.live import Live
from ..people.admins import Admins
from ..people.people import People, PeopleUnavailable
from ..people.removal import Removal, Removed
from ..people.removal_reads import Gone, RemovalReads
from ..people.roster import Roster
from ..workshop.installed_names import installed_names
from .admin_gate import ADMIN_ONLY, Admin, admin_only
from .models import ErrorResponse
from .people_models import (AddPersonRequest, AdminRequest, InstalledAutomation, PeopleResponse, Person as WirePerson,
                            RemovalPreview, RemovedPeopleResponse, RemovedPerson, Remover, wire_person)
from .person import Person

router = APIRouter()
log = logging.getLogger("ashley.api")
_READ: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "`unauthorized`: no live session"},
    503: {"model": ErrorResponse, "description": "`unavailable`: the database could not be reached"}}
_WRITE: dict[int | str, dict[str, Any]] = {
    **_READ, **ADMIN_ONLY,
    404: {"model": ErrorResponse, "description": "`not_found`: no person of the signed-in person's household has that id"},
    409: {"model": ErrorResponse, "description": "`last_admin`: they are the deployment's last admin; "
          "`admins_from_provider`: the sign-in provider's admin group decides who is an admin here; nothing changed"},
    422: {"model": ErrorResponse, "description": "a body or id outside the request's schema gets FastAPI's own "
          "validation error, which is not this schema"}}


def _error(status: int, code: Literal["not_found", "unavailable", "last_admin", "admins_from_provider", "yourself", "expired"],
           detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content=ErrorResponse(code=code, detail=detail).model_dump())


def _unavailable() -> JSONResponse:
    return _error(503, "unavailable", "people are unavailable right now; try again shortly")


async def _people(household_id: int) -> list[WirePerson] | None:
    found = await services.get(People).household(household_id)
    return None if found is None else [wire_person(p) for p in found.people]


def _from_provider(request: Request) -> bool:
    admin_group: str = request.app.state.settings.admin_group
    return bool(admin_group)


@router.get("/api/people", response_model=PeopleResponse, responses=_READ)
async def list_people(request: Request, signed_in: Person) -> PeopleResponse | JSONResponse:
    """200 `PeopleResponse`; 401 `unauthorized`; 503 `unavailable`."""
    try:
        people = await _people(signed_in.person.household_id)
    except PeopleUnavailable:
        return _unavailable()
    return PeopleResponse(people=people or [], admins_from="provider" if _from_provider(request) else "app")


@router.get("/api/people/removed", response_model=RemovedPeopleResponse, responses={**_READ, **ADMIN_ONLY})
async def list_removed(signed_in: Admin) -> RemovedPeopleResponse | JSONResponse:
    """200 `RemovedPeopleResponse`; 401 `unauthorized`; 403 `admin_only`; 503 `unavailable`."""
    try:
        found = await services.get(RemovalReads).removed(signed_in.person.household_id)
    except PeopleUnavailable:
        return _unavailable()
    return RemovedPeopleResponse(removed_people=[_removed(p) for p in found])


def _removed(p: Gone) -> RemovedPerson:
    by = None if p.by is None or p.by_name is None else Remover(id=p.by, name=p.by_name)
    return RemovedPerson(id=p.id, name=p.name, removed_at=p.at, removed_by=by, restorable_until=p.until,
                         expired=p.expired)


@router.get("/api/people/{person_id}/removal", response_model=RemovalPreview, responses={
    **_READ, **ADMIN_ONLY, 404: _WRITE[404], 422: _WRITE[422],
    503: {"model": ErrorResponse, "description": "`unavailable`: the database could not be reached, or they installed "
          "automations and Home Assistant could not be asked which it still has"}})
async def preview_removal(signed_in: Admin, person_id: int) -> RemovalPreview | JSONResponse:
    """What `DELETE /api/people/{person_id}` would touch: 200 `RemovalPreview`; 401 `unauthorized`; 403 `admin_only`;
    404 `not_found`, also for someone removed already; 503 `unavailable`, never a preview with a part missing, and no
    bar to removing them. It answers for the caller too, whom the DELETE refuses."""
    household_id = signed_in.person.household_id
    try:
        found = await services.get(RemovalReads).footprint(household_id, person_id)
        if found is None:
            return _error(404, "not_found", "there is no such person")
    except PeopleUnavailable:
        return _unavailable()
    named = await installed_names(household_id, found.automations)
    if named is None:
        return _error(503, "unavailable", "Home Assistant could not be asked about their automations; try again shortly")
    return RemovalPreview(private_chats=found.chats, projects=found.projects, own_facts=found.facts,
                          own_connections=found.connections, own_reminders=found.reminders, own_watches=found.watches,
                          automations=[InstalledAutomation(automation_id=i, name=n) for i, n in named],
                          proton_mailbox=found.proton_mailbox, keep_days=found.keep_days)


@router.put("/api/people/{person_id}/admin", response_model=WirePerson, responses=_WRITE)
async def put_admin(request: Request, signed_in: Admin, person_id: int,
                    body: AdminRequest) -> WirePerson | JSONResponse:
    """200 `Person`, as they are now; 401 `unauthorized`; 403 `admin_only` or `forbidden`; 404 `not_found`; 409
    `last_admin` or `admins_from_provider`; 503 `unavailable`."""
    me = signed_in.person
    if _from_provider(request):
        logs.info(log, "people.admin_refused", person=person_id, by=me.id, reason="admins_from_provider")
        return _error(409, "admins_from_provider", "the sign-in provider's admin group decides who is an admin here")
    try:
        outcome = await services.get(Admins).put(me.household_id, person_id, body.admin, me.id)
        people = await _people(me.household_id) if outcome == "set" else None
    except PeopleUnavailable:
        return _unavailable()
    if outcome == "last_admin":
        logs.info(log, "people.admin_refused", person=person_id, by=me.id, reason=outcome)
        return _error(409, "last_admin", "the deployment needs at least one admin")
    changed = next((p for p in people or [] if p.id == person_id), None)
    return _error(404, "not_found", "there is no such person") if changed is None else changed


@router.post("/api/people", status_code=201, response_model=WirePerson, responses={
    **_READ, **ADMIN_ONLY, 404: _WRITE[404], 422: _WRITE[422]})
async def add_person(signed_in: Admin, body: AddPersonRequest) -> WirePerson | JSONResponse:
    """201 `Person`, added to the admin's household and not an admin; 401 `unauthorized`; 403 `admin_only` or
    `forbidden`; 422 FastAPI's validation error for a name that is blank or too long; 503 `unavailable`."""
    me = signed_in.person
    try:
        added = await services.get(Roster).add(me.household_id, body.name, me.id)
    except PeopleUnavailable:
        return _unavailable()
    if added is None:
        return _error(404, "not_found", "there is no such household")
    return JSONResponse(status_code=201, content=wire_person(added).model_dump())


@router.delete("/api/people/{person_id}", status_code=204, response_class=Response, responses={
    **_READ, **ADMIN_ONLY, 404: _WRITE[404], 422: _WRITE[422],
    409: {"model": ErrorResponse, "description": "`yourself`: nobody removes themselves; nothing changed"}})
async def remove_person(signed_in: Admin, person_id: int) -> Response:
    """204, the person removed from the admin's household; 401 `unauthorized`; 403 `admin_only` (also for an admin removed or
    revoked while this was asked) or `forbidden`; 404 `not_found`, also for someone removed already; 409 `yourself`;
    503 `unavailable`."""
    me = signed_in.person
    try:
        outcome = await services.get(Removal).remove(me.household_id, person_id, me.id)
    except PeopleUnavailable:
        return _unavailable()
    if isinstance(outcome, Removed):
        services.get(Live).publish(PersonRemoved(Shown(me.household_id, person_id)))
        await _show_cancelled(me.household_id, person_id, outcome.jobs)
        return Response(status_code=204)
    logs.info(log, "people.remove_refused", person=person_id, by=me.id, reason=outcome)
    if outcome == "yourself":
        return _error(409, "yourself", "an admin cannot remove themselves")
    return admin_only() if outcome == "not_admin" else _error(404, "not_found", "there is no such person")


@router.post("/api/people/{person_id}/restore", response_model=WirePerson, responses={
    **_READ, **ADMIN_ONLY, 404: _WRITE[404], 422: _WRITE[422],
    409: {"model": ErrorResponse, "description": "`expired`: they were removed too long ago to be put back; nothing "
          "changed"}})
async def restore_person(signed_in: Admin, person_id: int) -> WirePerson | JSONResponse:
    """200 `Person`, back in the admin's household (also when they had not been removed); 401 `unauthorized`; 403 `admin_only`
    or `forbidden`; 404 `not_found`; 409 `expired`; 503 `unavailable`."""
    me = signed_in.person
    try:
        outcome = await services.get(Removal).restore(me.household_id, person_id, me.id)
        people = await _people(me.household_id) if outcome == "restored" else None
    except PeopleUnavailable:
        return _unavailable()
    if outcome != "restored":
        logs.info(log, "people.restore_refused", person=person_id, by=me.id, reason=outcome)
    if outcome == "not_admin":
        return admin_only()
    if outcome == "expired":
        return _error(409, "expired", "they were removed too long ago to be put back")
    back = next((p for p in people or [] if p.id == person_id), None)
    return _error(404, "not_found", "there is no such person") if back is None else back


async def _show_cancelled(household_id: int, person_id: int, jobs: tuple[int, ...]) -> None:
    """Each cancelled job's piece rewritten to say so, for when they are put back: the runner looks at no ended job again."""
    try:
        for job in jobs:
            await settle.shown(job, household_id, person_id)
    except JobsUnavailable:
        logs.warning(log, "people.jobs_unshown", person=person_id, jobs=len(jobs))
