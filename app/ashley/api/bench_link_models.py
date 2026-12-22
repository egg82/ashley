"""Wire models for the links between a bench's pieces (`ashley.workshop.links`): a link as a bench shows it, and the
commands that make and take one away."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ..text import NoNul


class BenchLink(BaseModel):
    """Piece `from_id` is `kind` (one of `WorkshopKinds.link_kinds`) of piece `to_id`."""

    from_id: int
    kind: str
    to_id: int


class LinkRequest(BaseModel):
    """Link piece `from_id` to piece `to_id` as `kind`: both on the layout. Refused `no_such_piece` for an end that is
    not, `bad_link` for a piece linked to itself or a kind `link_kinds` does not have, `already_linked` when it is. A
    link changes neither piece: not its version, nor what it last changed by."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["link"]
    from_id: int
    kind: NoNul = Field(min_length=1, max_length=64)
    to_id: int


class UnlinkRequest(BaseModel):
    """Take away the link of `kind` from piece `from_id` to piece `to_id`; refused as a link is, and `not_linked` when
    there is no such link."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["unlink"]
    from_id: int
    kind: NoNul = Field(min_length=1, max_length=64)
    to_id: int
