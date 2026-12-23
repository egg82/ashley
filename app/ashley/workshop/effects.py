"""What an Effect does to a bench's pieces, and the Effect that undoes one. Pure helpers of `decide`."""

from collections.abc import Mapping
from dataclasses import replace

from . import checklist, links as link_rules, saves as save_rules
from .commands import (Added, Archived, Cued, Edited, Effect, Installed, Linked, Moved, Pointed, Proposed, Ran, Removed,
                       Renamed, Restored, Saved, Shown, Uninstalled, Unlinked, Unsaved, piece_of)
from .checklist import ItemAdded, ItemDropped, Ticked
from .links import Links
from .saves import Saves
from .model import Piece, Text
from .holds import arranged, inserted, withdrawn


def apply(pieces: tuple[Piece, ...], effect: Effect, seq: int) -> tuple[Piece, ...]:
    """`pieces` (in order) after `effect`, made by command `seq`, laid out so their orders are 0 to n-1 again, a held piece's kept where it can be (`holds`). A
    `Ran`, `Cued`, `Pointed`, `Shown`, `Proposed`, `Installed`, `Uninstalled`, `Renamed`, `Linked`, `Unlinked`, `Saved` or `Unsaved` leaves them as they are (what an install changes is
    outside the bench); an archive takes the piece out as a removal does, a restore puts it in as an add."""
    if isinstance(effect, (Ran, Cued, Pointed, Shown, Proposed, Installed, Uninstalled, Renamed, Linked, Unlinked, Saved,
                           Unsaved)):
        return pieces
    if isinstance(effect, (Added, Restored)):
        return inserted(list(pieces), effect.piece)
    if isinstance(effect, (Removed, Archived)):
        return withdrawn([p for p in pieces if p.id != effect.piece.id])
    if isinstance(effect, Edited):
        return tuple(replace(p, text=effect.after, version=p.version + 1, changed_by=seq,
                             outside=not effect.vouched and (p.outside or effect.outside))
                     if p.id == effect.piece_id else p for p in pieces)
    if isinstance(effect, (Ticked, ItemAdded, ItemDropped)):
        return tuple(replace(p, text=Text(p.text.title, checklist.applied(p.text.body, effect)), version=p.version + 1,
                             changed_by=seq) if p.id == effect.piece_id else p for p in pieces)
    return arranged(pieces, effect, seq)


def titled(title: str, effect: Effect) -> str:
    """The bench's title after `effect`."""
    return effect.after if isinstance(effect, Renamed) else title


def shelved(shelf: tuple[Piece, ...], effect: Effect, seq: int) -> tuple[Piece, ...]:
    """The shelf (most recently archived first) after `effect`, made by command `seq`: an archived piece goes first,
    its `changed_by` the archive's; a restored one leaves it; any other effect leaves it as it is."""
    if isinstance(effect, Archived):
        return (replace(effect.piece, changed_by=seq), *shelf)
    if isinstance(effect, Restored):
        return tuple(p for p in shelf if p.id != effect.piece.id)
    return shelf


def _changes_nothing(effect: Effect) -> bool:
    return isinstance(effect, (Ran, Cued, Pointed, Shown, Proposed)) or (isinstance(effect, Installed) and effect.shadow)


def _target(effect: Effect) -> tuple[object, ...]:
    """What `effect` changed, as undo tells changes apart: the bench (a rename), a link, a piece's save, a piece, or one
    item of a checklist piece (the piece's target and the item's id). A link is not a change of either end piece, nor a
    save of its piece."""
    if isinstance(effect, Renamed):
        return ("bench",)
    if isinstance(effect, (Linked, Unlinked)):
        return ("link", effect.link)
    if isinstance(effect, (Saved, Unsaved)):
        return ("saved", effect.piece_id)
    if isinstance(effect, Ticked):
        return ("piece", effect.piece_id, effect.item_id)
    if isinstance(effect, (ItemAdded, ItemDropped)):
        return ("piece", effect.piece_id, effect.item.id)
    return ("piece", piece_of(effect))


def settled(effect: Effect, effects: Mapping[int, Effect], undos: Mapping[int, int], done_seq: int) -> bool:
    """Whether what `effect` (command `done_seq`) changed, its piece, link or the bench's title, is as that command left
    it: every later effect on it is a command that a later undo took back, or such an undo. A `Ran`, a `Cued`, a `Pointed`, a `Shown` or a `Proposed` changed nothing, so it
    never counts; an `Installed` does, so a change before an install is undone only after the install is, except a shadow
    run's, which changed nothing of the piece."""
    taken_back = set(undos.values())
    target = _target(effect)
    return all(s in taken_back or undos.get(s, 0) > done_seq
               for s, e in effects.items()
               if s > done_seq and not _changes_nothing(e) and _target(e)[:len(target)] == target)


def inverse(effect: Effect, pieces: tuple[Piece, ...], shelf: tuple[Piece, ...], title: str,
            effects: Mapping[int, Effect], undos: Mapping[int, int], done_seq: int, seq: int,
            links: Links = frozenset(), saves: Saves = frozenset()) -> Effect | None:
    """The effect that undoes `effect` (what command `done_seq` did) as command `seq`, on `pieces`, `shelf`, `links` and bench
    `title` as they stand, `effects` as done so far and `undos` (undo `seq` to the `seq` it undid); None when the piece has changed
    since (`settled` fails, or a removed piece is back, or `effect` is a `Ran`, `Cued`, `Pointed`, `Shown` or `Proposed`, which nothing undoes). An
    archive is undone by restoring the piece to its old order (or last), a restore by archiving it again, an install
    by an `Uninstalled` naming it, a rename by renaming the bench back, a link by unlinking and an unlink by linking
    (`links.inverse`), a save by unsaving and an unsave by saving (`saves.inverse`)."""
    if isinstance(effect, (Ran, Cued, Pointed, Shown, Proposed, Uninstalled, ItemDropped)):
        return None
    if isinstance(effect, (Linked, Unlinked)):
        return link_rules.inverse(effect, links) if settled(effect, effects, undos, done_seq) else None
    if isinstance(effect, (Saved, Unsaved)):
        return save_rules.inverse(effect, saves) if settled(effect, effects, undos, done_seq) else None
    if isinstance(effect, Installed) and effect.shadow:
        return Uninstalled(effect.piece_id, done_seq, effect.automation_id)
    if isinstance(effect, Renamed):
        return Renamed(title, effect.before) if settled(effect, effects, undos, done_seq) else None
    current = next((p for p in pieces if p.id == piece_of(effect)), None)
    if not settled(effect, effects, undos, done_seq):
        return None
    if isinstance(effect, Archived):
        kept = next((p for p in shelf if p.id == effect.piece.id), None)
        if kept is None:
            return None
        order = min(effect.piece.place.order, len(pieces))
        return Restored(replace(kept, place=replace(kept.place, order=order), changed_by=seq))
    if isinstance(effect, Removed):
        if current is not None:
            return None
        order = min(effect.piece.place.order, len(pieces))
        return Added(replace(effect.piece, place=replace(effect.piece.place, order=order), changed_by=seq))
    if current is None:
        return None
    if isinstance(effect, (Ticked, ItemAdded)):
        return checklist.inverse(effect, current.text.body)
    if isinstance(effect, Added):
        return Removed(current)
    if isinstance(effect, Restored):
        return Archived(current)
    if isinstance(effect, Installed):
        return Uninstalled(current.id, done_seq, effect.automation_id)
    if isinstance(effect, Edited):
        return Edited(current.id, current.text, effect.before, effect.vouched)
    last = len(pieces) - 1
    return Moved(current.id, current.place, replace(effect.before, order=min(effect.before.order, last)))
