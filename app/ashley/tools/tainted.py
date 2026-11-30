"""What tainted the turn a tool call runs in, for the tools whose writes outlast it: `Outside` binds it around each call
it runs (`bound`), and a reminder, a watch, a bench piece or a list a tainted turn writes records it (`current`), so
what is read back later carries it (`decisions.md`, "A turn that has read outside words asks before it does anything
consequential the person did not ask for"). None outside a tainted turn, which is also what a call outside any turn sees.
The turn itself (`made_in`) is bound tainted or not: a reminder or watch keeps it to show what asked for it, and only
`current` says whether the turn was tainted."""

from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar

from ..workshop.model import By

_BOUND: ContextVar[str | None] = ContextVar("ashley_tainted", default=None)
_MADE_IN: ContextVar[tuple[int, int] | None] = ContextVar("ashley_made_in", default=None)
_TURN: ContextVar[int | None] = ContextVar("ashley_turn", default=None)


def current() -> str | None:
    """The origin or the tool that tainted the turn this call runs in; None when it is not tainted."""
    return _BOUND.get()


def made_in() -> tuple[int, int] | None:
    """The conversation and turn this call runs in, tainted or not, which a reminder or watch it makes keeps
    (`Reminder.made_in`); None outside a turn or when the turn has no stored turn."""
    return _MADE_IN.get()


def turn() -> int | None:
    """The person turn this call runs in, tainted or not, which a change of hers to a bench is logged with (`By.turn`);
    None outside a turn."""
    return _TURN.get()


@contextmanager
def bound(by: str | None, turn: tuple[int, int] | None = None) -> Generator[None]:
    """`current` is `by` inside the block, `made_in` is `turn`, and `turn` is its person turn."""
    token, turn_token = _BOUND.set(by), _MADE_IN.set(turn)
    person_token = _TURN.set(None if turn is None else turn[1])
    try:
        yield
    finally:
        _TURN.reset(person_token)
        _MADE_IN.reset(turn_token)
        _BOUND.reset(token)


def her() -> By:
    """Her as the author of a change to a bench, in the turn it is made in (`turn`): `outside` when that turn has read
    outside words, which marks the piece it adds or edits (`workshop.model.Piece.outside`)."""
    return By(None, outside=current() is not None, turn=turn())
