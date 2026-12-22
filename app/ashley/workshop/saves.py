"""Saving a bench's pieces: the `Save` and `Unsave` Commands, their effects, and the pure rules `decide` judges them by.
A save is a mark the person keeps on a piece, not a change of it: it never touches a piece's text, version, place or
`changed_by`, so saving never makes an edit stale and an undo of a piece's change never waits on a save.

The bench keeps every save made and not unsaved, even while the piece is off the layout (removed or shelved), so a
piece brought back by an undo or a restore comes back saved. What a saved piece is read as is the newest version of
its chain (`newest`), found by walking `version_of` links on read, so nothing stored has to follow a new version."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from .links import PieceLink
from .model import By, Piece
from .reasons import Reason

VERSION_OF = "version_of"
"""The link kind whose from piece replaces its to piece (`workshop.json`'s `link_kinds`)."""


@dataclass(frozen=True)
class Save:
    """Save piece `piece_id`, which is on the layout and not saved."""

    by: By
    piece_id: int


@dataclass(frozen=True)
class Unsave:
    """Take the save off piece `piece_id`, which is on the layout or the shelf and saved."""

    by: By
    piece_id: int


@dataclass(frozen=True)
class Saved:
    """Piece `piece_id` was saved. It changes no piece, and is undone by an `Unsaved` of the same piece."""

    piece_id: int


@dataclass(frozen=True)
class Unsaved:
    """Piece `piece_id`'s save was taken off. It changes no piece, and is undone by a `Saved` of the same piece."""

    piece_id: int


Saves = frozenset[int]


@dataclass(frozen=True)
class SavedPiece:
    """Piece `piece_id` of bench `bench_id` is saved, since `saved_at`; `newest_id` is the newest version of its chain
    (`newest`), `piece_id` itself when it has none. `id` orders a person's saves, the newest save the highest."""

    id: int
    bench_id: int
    piece_id: int
    newest_id: int
    saved_at: datetime


def judged(pieces: tuple[Piece, ...], shelf: tuple[Piece, ...], saves: Saves,
           command: Save | Unsave) -> Saved | Unsaved | Reason:
    """`command` judged against the layout's `pieces`, the `shelf` and the bench's `saves`, the first refusal that
    applies in this order: `no_such_piece` (a Save of a piece not on the layout, an Unsave of one on neither the layout
    nor the shelf), then `already_saved` for a Save of a saved piece, `not_saved` for an Unsave of one not saved."""
    on = {p.id for p in (*pieces, *(shelf if isinstance(command, Unsave) else ()))}
    if command.piece_id not in on:
        return "no_such_piece"
    held = command.piece_id in saves
    if isinstance(command, Save):
        return "already_saved" if held else Saved(command.piece_id)
    return Unsaved(command.piece_id) if held else "not_saved"


def saved(saves: Saves, effect: object) -> Saves:
    """The bench's saves after `effect`; any effect but a `Saved` or `Unsaved` leaves them as they are."""
    if isinstance(effect, Saved):
        return saves | {effect.piece_id}
    if isinstance(effect, Unsaved):
        return saves - {effect.piece_id}
    return saves


def inverse(effect: Saved | Unsaved, saves: Saves) -> Saved | Unsaved | None:
    """The effect that undoes `effect` on the bench's `saves` as they stand; None when the save is not as `effect` left
    it. A piece off the layout does not stop it."""
    if isinstance(effect, Saved):
        return Unsaved(effect.piece_id) if effect.piece_id in saves else None
    return Saved(effect.piece_id) if effect.piece_id not in saves else None


def newest(piece_id: int, links: Iterable[PieceLink], on: Iterable[int]) -> int:
    """The newest version of `piece_id`'s chain. Its later versions are the pieces among `on` (the layout's ids) that
    reach it by `version_of` links (from the newer to the older); the newest is, of those with no later version of
    their own, the one made last (the highest id, which is the `seq` of the Add that made it), so a branch is settled
    by which end was made most recently. Where the later versions only loop (a cycle of links), it is the one of them
    made last; with no later version on the layout, `piece_id`."""
    present = set(on)
    later: dict[int, set[int]] = {}
    for k in links:
        if k.kind == VERSION_OF and k.from_id in present:
            later.setdefault(k.to_id, set()).add(k.from_id)
    reached: set[int] = set()
    todo = list(later.get(piece_id, ()))
    while todo:
        step = todo.pop()
        if step not in reached and step != piece_id:
            reached.add(step)
            todo.extend(later.get(step, ()))
    ends = [p for p in reached if not later.get(p, set()) - {piece_id}]
    return max(ends or reached, default=piece_id)
