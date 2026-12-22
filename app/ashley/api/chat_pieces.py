"""The pieces her commands touched, shown under her answer as runs and looks are."""

from collections.abc import Awaitable, Callable, Mapping, Sequence

from ..conversations.answers import answer_of
from ..conversations.model import Turn

Pieces = Mapping[int, tuple[int, ...]]
Touched = Callable[[frozenset[int]], Awaitable[tuple[Pieces, Pieces]]]
"""Given person turn ids, the pieces her commands made in each touched (`Workshop.turn_pieces`) and those the person's
own did (`Workshop.own_turn_pieces`)."""


def under_answers(turns: Sequence[Turn], touched: Pieces, own: Pieces) -> dict[int, list[int]]:
    """The sorted piece ids to show under each turn, keyed by its id: under a turn of hers, those `touched` by the person
    turn it answers (keyed by person turn id), and under a person's turn, those their `own` changes made in it (an
    upload, a change sent from the chat). A person turn with no answer yet shows none of hers."""
    answers = answer_of(turns)
    under = {t: list(ids) for t, ids in own.items()}
    for t, ids in touched.items():
        if t in answers:
            under[answers[t]] = list(ids)
    return under
