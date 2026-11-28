"""The wire models of the sign-ins waiting to be let in (`ashley.api.signin_waiting`)."""

from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .people_models import PersonName


class WaitingSignin(BaseModel):
    """An account the sign-in provider vouched for that no person has. `signin_id` is the first 12 hex of its sub's SHA-256, the
    one name the log carries too; the sub itself is never served. `username` is the provider's name for it. `dismissed`
    is whether an admin said it is not the household's."""

    signin_id: Annotated[str, Field(pattern=r"^[0-9a-f]{12}$")]
    username: str
    last_tried_at: datetime
    dismissed: bool


class WaitingResponse(BaseModel):
    """The sign-ins waiting, most recently tried first. The dismissed ones are included only when an admin asked for them."""

    signins: list[WaitingSignin]


class MapRequest(BaseModel):
    """Who the sign-in is for: an existing `person_id` of the admin's household, or the `name` of a new person added to
    it. Exactly one."""

    model_config = ConfigDict(extra="forbid")

    person_id: Annotated[int, Field(ge=1)] | None = None
    name: PersonName | None = None

    @model_validator(mode="after")
    def _one(self) -> Self:
        if (self.person_id is None) == (self.name is None):
            raise ValueError("name a person_id or a name, not both and not neither")
        return self


class DismissRequest(BaseModel):
    """Whether the sign-in is to be dismissed as not the household's."""

    model_config = ConfigDict(extra="forbid")

    dismissed: bool
