"""Wire models for a person's saved pieces (`ashley.workshop.saves`): a saved piece as a bench and the saved list show
it, and the commands that save and unsave one."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from ..workshop import saves


class SavedPiece(BaseModel):
    """Piece `piece_id` of bench `bench_id` is saved, since `saved_at`. `newest_id` is the newest version of what was
    saved: the pieces on the layout made as later versions of it (linked `version_of`, from the newer to the older), of
    those with no later version of their own the one made last; `piece_id` itself when there is none. `id` orders the
    person's saves, the newest save the highest, and is what `before` takes to page past it. `chat_id` is the person's
    own chat, not deleted, on bench `bench_id`, whose conversations list `newest_id` in a turn's `piece_ids`: of
    several, the one whose turn made it; null when none does."""

    id: int
    bench_id: int
    piece_id: int
    newest_id: int
    saved_at: datetime
    chat_id: int | None


class SavedList(BaseModel):
    """Saved pieces, the newest save first. `next_before` is the `before` that fetches the page after, null at the
    end."""

    saved: list[SavedPiece]
    next_before: int | None


class SaveRequest(BaseModel):
    """Save piece `piece_id`, which is on the layout. Refused `no_such_piece` for one that is not (a shelved piece is
    not), `already_saved` when it is saved. A save changes nothing of the piece: not its version, nor what it last
    changed by."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["save"]
    piece_id: int


class UnsaveRequest(BaseModel):
    """Take the save off piece `piece_id`, on the layout or the shelf. Refused `no_such_piece` for one on neither,
    `not_saved` when it is not saved."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["unsave"]
    piece_id: int


def saved_piece(saved: saves.SavedPiece, chat_id: int | None) -> SavedPiece:
    return SavedPiece(id=saved.id, bench_id=saved.bench_id, piece_id=saved.piece_id, newest_id=saved.newest_id,
                      saved_at=saved.saved_at, chat_id=chat_id)
