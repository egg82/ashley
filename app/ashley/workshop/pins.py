"""Judging a Move (`decide`): its order, and the pin, box and hold it sets, clears or keeps. Only a person's moves set a
pin, a box or a hold, since her tools offer none (`tools.bench_specs`, `tools.screen_specs`). A held screen piece keeps
its order and size from her: `held_against` refuses her Move, Remove or Archive of it, and `arranged` renumbers only the
free slots."""

from dataclasses import replace

from .commands import Archive, Command, Effect, Keep, Move, Moved, Reason, Remove, piece_of
from .model import Box, By, Piece, Pin, Place
from .rules import Layout


def held_against(piece: Piece, command: Command, layout: Layout | None) -> bool:
    """Whether `command` is her Move, Remove or Archive of `piece`, a held piece of a screen (`layout` None)."""
    return (layout is None and piece.place.held and command.by.person_id is None
            and isinstance(command, (Move, Remove, Archive)))


def moved(piece: Piece, pieces: tuple[Piece, ...], command: Move, layout: Layout | None) -> Moved | Reason:
    """`piece`, one of the layout's `pieces`, moved by `command` under `layout` (None: a screen's rules, which set no pin
    or box). `bad_place` for an order past the last piece's, a pin, box or hold `command` sets that `layout` does not hold
    (a hold is a screen's), or a hold on the order of another held piece. What `command` leaves `KEEP` stays as the piece
    has it."""
    if command.place.order >= len(pieces):
        return "bad_place"
    pin = piece.place.pin if isinstance(command.pin, Keep) else command.pin
    box = piece.place.box if isinstance(command.box, Keep) else command.box
    held = piece.place.held if isinstance(command.held, Keep) else command.held
    if not _holds(layout, None if isinstance(command.pin, Keep) else command.pin,
                  None if isinstance(command.box, Keep) else command.box) or (held and layout is not None):
        return "bad_place"
    after = Place(command.place.order, command.place.size, pin, box, held)
    return "bad_place" if collides(pieces, piece.id, after) else Moved(piece.id, piece.place, after)


def collides(pieces: tuple[Piece, ...], piece_id: int, after: Place) -> bool:
    """Whether `after`, held, is at the order of another held piece of `pieces`."""
    return after.held and any(p.id != piece_id and p.place.held and p.place.order == after.order for p in pieces)


def undoes_hold(pieces: tuple[Piece, ...], undone: Effect, by: By) -> bool:
    """Whether her undo, which would do `undone`, would move, remove or archive a held piece of `pieces`, or set or clear
    a hold: only a person lets go of a hold."""
    found = next((p for p in pieces if p.id == piece_of(undone)), None)
    if by.person_id is not None or found is None:
        return False
    return found.place.held or (isinstance(undone, Moved) and undone.after.held)


def arranged(pieces: tuple[Piece, ...], effect: Moved, seq: int) -> tuple[Piece, ...]:
    """`pieces` after `effect`, made by command `seq`: the held pieces keep their orders (and the mover its asked order,
    when it is held), and the others fill the remaining orders in their old order, the mover among them at the place
    its order asks for. With nothing held, this is the plain renumbering."""
    others = [p for p in pieces if p.id != effect.piece_id]
    mover = next(p for p in pieces if p.id == effect.piece_id)
    return inserted(others, replace(mover, place=effect.after, changed_by=seq))


def inserted(others: list[Piece], piece: Piece) -> tuple[Piece, ...]:
    """`others` (in order) with `piece` come in at its order: as `arranged` lays out a move."""
    held = [p for p in others if p.place.held]
    free = [p for p in others if not p.place.held]
    if piece.place.held:
        return _slotted(len(others) + 1, [*held, piece], free)
    fixed = {p.place.order for p in held}
    slots = [i for i in range(len(others) + 1) if i not in fixed]
    free.insert(sum(s < piece.place.order for s in slots), piece)
    return _slotted(len(others) + 1, held, free)


def withdrawn(rest: list[Piece]) -> tuple[Piece, ...]:
    """`rest` (in order), what is left of a bench when a piece goes off it: a held piece keeps its order unless the bench
    is now too short for it, when it takes the last order left over (orders stay 0 to n-1)."""
    return _slotted(len(rest), [p for p in rest if p.place.held], [p for p in rest if not p.place.held])


def _slotted(n: int, held: list[Piece], free: list[Piece]) -> tuple[Piece, ...]:
    """The `n` pieces by order: each of `held` at its order (the earlier of two at one order), one with no order of its
    own left (past the last, or taken) at the last unclaimed order, and `free` in their order in the rest."""
    at: dict[int, Piece] = {}
    strays: list[Piece] = []
    for p in sorted(held, key=lambda h: h.place.order):
        if p.place.order < n and p.place.order not in at:
            at[p.place.order] = p
        else:
            strays.append(p)
    open_orders = [i for i in range(n) if i not in at]
    for order, p in zip(open_orders[len(open_orders) - len(strays):], strays, strict=True):
        at[order] = p
    for order, p in zip([i for i in open_orders if i not in at], free, strict=True):
        at[order] = p
    return tuple(p if p.place.order == i else replace(p, place=replace(p.place, order=i)) for i, p in sorted(at.items()))


def _holds(layout: Layout | None, pin: Pin | None, box: Box | None) -> bool:
    """Whether `layout` holds the `pin` and `box` a move sets (None for one it clears or keeps)."""
    if pin is None and box is None:
        return True
    if layout is None:
        return False
    pin_ok = pin is None or max(abs(pin.x), abs(pin.y)) <= layout.pin_reach
    box_ok = box is None or (layout.min_w <= box.w <= layout.max_w and layout.min_h <= box.h <= layout.max_h)
    return pin_ok and box_ok
