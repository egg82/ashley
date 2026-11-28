"""A held piece on a device's screen bench: its order and size belong to a person, so her moves leave them where they are."""

from typing import Any

import pytest
from ashley.workshop import rules as workshop_rules
from ashley.workshop import screen_seed
from ashley.workshop.commands import Command, Move
from ashley.workshop.decide import Accepted, replay
from ashley.workshop.model import HER, By, Place

SCREEN = workshop_rules.load_screen()
ALANA = By(7)
CLOCK, HOME, CONTROLS, CONVERSATION = 1, 2, 3, 4


def laid_out(*after: Command) -> Accepted:
    seeded = list(screen_seed.commands(screen_seed.load(SCREEN), SCREEN, ()))
    last = replay([*seeded, *after], SCREEN, screen_seed.TITLE)[-1]
    assert isinstance(last, Accepted), last
    return last


def orders(state: Accepted) -> dict[int, int]:
    return {p.id: p.place.order for p in state.state.pieces}


@pytest.mark.xfail(strict=True, reason="a held piece's order shifts when her move of another piece renumbers the screen")
def test_her_move_of_another_piece_leaves_a_held_pieces_order_where_it_was() -> None:
    held: dict[str, Any] = {"held": True}
    pinned = Move(ALANA, HOME, Place(1, "small"), **held)
    got = laid_out(pinned, Move(HER, CLOCK, Place(3, "small")))
    assert orders(got)[HOME] == 1
