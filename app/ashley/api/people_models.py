"""The wire models of a person: who is signed in (`ashley.api.signin`), the people routes (`ashley.api.people`), and the
`Person` every other route serves."""

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from ..people import model
from ..people.fields import NAME_MAX
from ..text import NoNul


class Person(BaseModel):
    """One person of a household, as they are known to her. `name` is theirs to see; it is never logged. `admin` is
    whether they may change what the whole deployment shares (a model provider's key, who else is an admin); the
    server checks it on every such change, so a client uses it only to show or hide those actions."""

    id: int
    household_id: int
    name: str
    admin: bool


def wire_person(p: model.Person) -> Person:
    """A person as every route serves one."""
    return Person(id=p.id, household_id=p.household_id, name=p.name, admin=p.admin)


class MeResponse(BaseModel):
    """Who this browser is signed in as."""

    person: Person


class PeopleResponse(BaseModel):
    """The signed-in person's household's people, ordered by id, each with whether they are an admin now.
    `admins_from` says who decides that: `app`, an admin here (`PUT /api/people/{id}/admin`); `provider`, the sign-in
    provider's admin group alone (`ADMIN_GROUP`), read at each sign-in, and nobody grants or revokes here. Under
    `provider`, a person is an admin now while a live session of theirs was opened by a sign-in the group named them
    in."""

    people: list[Person]
    admins_from: Literal["app", "provider"]


class AdminRequest(BaseModel):
    """Whether the person is to be an admin of the deployment."""

    model_config = ConfigDict(extra="forbid")

    admin: bool


def _trimmed(value: Any) -> Any:
    return value.strip() if isinstance(value, str) else value


PersonName = Annotated[NoNul, Field(min_length=1, max_length=NAME_MAX), BeforeValidator(_trimmed)]
"""A new person's name, trimmed and then 1 to 80 characters."""
HouseholdName = Annotated[NoNul, Field(max_length=NAME_MAX), BeforeValidator(_trimmed)]
"""A household's name, trimmed and then at most 80 characters; empty when it has none."""


class AddPersonRequest(BaseModel):
    """A person to add to the signed-in admin's household. `name` is trimmed, then 1 to 80 characters."""

    model_config = ConfigDict(extra="forbid")

    name: PersonName


class InstalledAutomation(BaseModel):
    """An automation in the household's Home Assistant: its id there, and the name Home Assistant shows it by."""

    automation_id: str
    name: str


class RemovalPreview(BaseModel):
    """What removing one person would touch. The `private_` and `own_` counts are of what is theirs alone, kept and
    out of everyone's reach while they are removed, and erased `keep_days` after; nothing of what a count is of is
    served. `private_chats`: their chats, not counting deleted ones. `projects`: their projects, open and closed; a
    chat's own pieces are not one. `own_facts`: what she holds now as their private memory, their discreet
    memory that is not about someone else, and every fact about them that no one else owns; older versions of a fact go with it uncounted. `own_connections`: every
    connection of theirs, one they shared with the household included; one they gave the household stays.
    `own_reminders`: reminders for them still to fire that no one else set; one someone else set for them, or they
    set for someone else, stays and is not counted. `own_watches`: their watches that have not ended. `automations`: those they installed from a project
    that Home Assistant still has, switched on or off; they keep running. It is null when they installed some and Home
    Assistant could not be asked which it still has; an empty list says there are none. `proton_mailbox`: whether
    Proton Bridge holds an account of theirs, which it goes on syncing until the account is signed out. `keep_days`:
    for how many days after removal they can be put back; then what the counts are of is erased for good."""

    private_chats: int
    projects: int
    own_facts: int
    own_connections: int
    own_reminders: int
    own_watches: int
    automations: list[InstalledAutomation] | None
    proton_mailbox: bool
    keep_days: int


class Remover(BaseModel):
    """The admin who removed someone, who may since have been removed too."""

    id: int
    name: str


class RemovedPerson(BaseModel):
    """A removed person who is not erased. `removed_by` is null when no remover was recorded. `restorable_until` is
    when `POST /api/people/{id}/restore` stops working for them, and `expired` whether that has passed, after which what was
    theirs alone is erased and they leave this list."""

    id: int
    name: str
    removed_at: datetime
    removed_by: Remover | None
    restorable_until: datetime
    expired: bool


class RemovedPeopleResponse(BaseModel):
    """The signed-in admin's household's removed people, the latest removed first; someone erased is not listed."""

    removed_people: list[RemovedPerson]
