"""Wire model for a person's change made as a new version of a piece (`ashley.workshop.new_version`)."""

from pydantic import BaseModel, ConfigDict, Field

from ..text import NoNul
from ..workshop import rules as workshop_rules

_RULES = workshop_rules.load()


class NewVersionRequest(BaseModel):
    """The `title` and `body` of a piece's next version: a new piece of its kind, linked `version_of` it, which is left
    as it was."""

    model_config = ConfigDict(extra="forbid")

    title: NoNul = Field(max_length=_RULES.title_max_chars)
    body: NoNul = Field(max_length=max(k.max_chars for k in _RULES.kinds.values()))
