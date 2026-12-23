"""The commands that change one item of a checklist piece (`workshop.checklist`). Neither names a version of the piece,
so two made at once both land."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ..workshop.checklist import MAX_GROUP, MAX_HOW_MUCH, MAX_TEXT
from .models import NoNul


class TickRequest(BaseModel):
    """Set item `item_id` of checklist piece `piece_id` done, or not done. Refused `not_checklist`, `no_such_item`, or
    `already_ticked` when the item is so already."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["tick"]
    piece_id: int
    item_id: int
    done: bool


class AddItemRequest(BaseModel):
    """Add an item, not done, last in checklist piece `piece_id`, under `group`. Refused `not_checklist`,
    `bad_checklist` (only whitespace) or `too_long`."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["add_item"]
    piece_id: int
    text: NoNul = Field(min_length=1, max_length=MAX_TEXT)
    group: NoNul | None = Field(default=None, min_length=1, max_length=MAX_GROUP)
    how_much: NoNul | None = Field(default=None, min_length=1, max_length=MAX_HOW_MUCH)
