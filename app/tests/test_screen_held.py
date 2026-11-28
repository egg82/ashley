"""A held piece on a device's screen bench: its order and size belong to a person, so her moves, removals and undos leave
them where they are, and a person's move that holds or releases it undoes like any move."""

import pytest
from ashley.workshop import rules as workshop_rules
from ashley.workshop import screen_seed
from ashley.workshop.codec import decode_command, decode_effect, encode_command, encode_effect
from ashley.workshop.commands import KEEP, Archive, Command, Move, Moved, Remove, Undo
from ashley.workshop.decide import Accepted, Decision, Refused, replay
from ashley.workshop.model import HER, By, Place
from ashley.workshop.rules import Layout, Rules

SCREEN = workshop_rules.load_screen()
ALANA = By(7)
CLOCK, HOME, CONTROLS, CONVERSATION = 1, 2, 3, 4
SEEDED = 4


def decided(*after: Command, rules: Rules = SCREEN) -> Decision:
    seeded = list(screen_seed.commands(screen_seed.load(SCREEN), SCREEN, ()))
    return replay([*seeded, *after], rules, screen_seed.TITLE)[-1]


def laid_out(*after: Command) -> Accepted:
    last = decided(*after)
    assert isinstance(last, Accepted), last
    return last


def refusal(*after: Command) -> str:
    last = decided(*after)
    assert isinstance(last, Refused), last
    return last.reason


def orders(state: Accepted) -> dict[int, int]:
    return {p.id: p.place.order for p in state.state.pieces}


def hold(piece_id: int, order: int, by: By = ALANA, held: bool = True) -> Move:
    return Move(by, piece_id, Place(order, "small"), held=held)


def test_a_persons_move_holds_a_piece_and_its_undo_lets_it_go() -> None:
    held = laid_out(hold(HOME, 1))
    assert next(p for p in held.state.pieces if p.id == HOME).place.held
    freed = laid_out(hold(HOME, 1), Undo(ALANA, SEEDED + 1))
    assert not next(p for p in freed.state.pieces if p.id == HOME).place.held


def test_a_move_that_leaves_held_out_keeps_the_hold() -> None:
    kept = laid_out(hold(HOME, 1), Move(ALANA, HOME, Place(2, "large")))
    home = next(p for p in kept.state.pieces if p.id == HOME)
    assert home.place.held and home.place.size == "large"
    released = laid_out(hold(HOME, 1), hold(HOME, 1, held=False))
    assert not next(p for p in released.state.pieces if p.id == HOME).place.held


def test_her_move_of_another_piece_leaves_a_held_pieces_order_where_it_was() -> None:
    got = laid_out(hold(HOME, 1), Move(HER, CLOCK, Place(3, "small")))
    assert orders(got) == {CONTROLS: 0, HOME: 1, CONVERSATION: 2, CLOCK: 3}


def test_her_move_of_the_last_piece_to_the_front_leaves_the_held_one_too() -> None:
    got = laid_out(hold(CONTROLS, 2), Move(HER, CONVERSATION, Place(0, "full")))
    assert orders(got) == {CONVERSATION: 0, CLOCK: 1, CONTROLS: 2, HOME: 3}


def test_her_move_or_remove_of_a_held_piece_is_refused_held() -> None:
    assert refusal(hold(HOME, 1), Move(HER, HOME, Place(3, "small"))) == "held"
    assert refusal(hold(HOME, 1), Remove(HER, HOME)) == "held"
    assert refusal(hold(HOME, 1), Archive(HER, HOME)) == "held"


def test_a_person_may_still_move_or_remove_a_held_piece() -> None:
    assert orders(laid_out(hold(HOME, 1), Move(ALANA, HOME, Place(3, "small"))))[HOME] == 3
    assert HOME not in orders(laid_out(hold(HOME, 1), Remove(ALANA, HOME)))


def test_her_undo_that_would_move_or_release_a_held_piece_is_refused_held() -> None:
    assert refusal(hold(HOME, 1), Undo(HER, SEEDED + 1)) == "held"
    assert refusal(Move(ALANA, HOME, Place(3, "small")), hold(HOME, 3), Undo(HER, SEEDED + 2)) == "held"


def test_a_hold_on_the_order_of_another_held_piece_is_refused_bad_place() -> None:
    assert refusal(hold(HOME, 1), hold(CLOCK, 1)) == "bad_place"


def test_a_bench_with_a_layout_refuses_a_hold() -> None:
    bench = Rules(SCREEN.kinds, SCREEN.max_pieces, SCREEN.title_max_chars, SCREEN.recent_commands, SCREEN.undo_window,
                  layout=Layout(pin_reach=100, min_w=1, max_w=10, min_h=1, max_h=10))
    last = decided(hold(HOME, 1), rules=bench)
    assert isinstance(last, Refused) and last.reason == "bad_place"


def test_a_hold_is_stored_in_the_log_and_the_effect_and_a_row_without_one_decodes_as_kept() -> None:
    move = hold(HOME, 1)
    assert decode_command(encode_command(move), ALANA) == move
    plain = Move(ALANA, HOME, Place(1, "small"))
    assert "held" not in encode_command(plain)
    kept = decode_command(encode_command(plain), ALANA)
    assert isinstance(kept, Move) and kept.held is KEEP
    effect = Moved(HOME, Place(1, "small"), Place(1, "small", held=True))
    assert decode_effect(encode_effect(effect)) == effect


def test_a_moves_place_carries_no_hold() -> None:
    with pytest.raises(ValueError):
        Move(ALANA, HOME, Place(1, "small", held=True))


def test_her_add_remove_or_archive_of_a_free_piece_leaves_a_held_pieces_order() -> None:
    removed = laid_out(hold(HOME, 1), Remove(HER, CLOCK))
    assert orders(removed) == {HOME: 1, CONTROLS: 0, CONVERSATION: 2}
    archived = laid_out(hold(HOME, 1), Archive(HER, CLOCK))
    assert orders(archived) == {HOME: 1, CONTROLS: 0, CONVERSATION: 2}
    added = laid_out(hold(HOME, 1), Remove(HER, CLOCK), Undo(ALANA, SEEDED + 2))
    assert orders(added) == {CLOCK: 0, HOME: 1, CONTROLS: 2, CONVERSATION: 3}


def test_a_removal_that_leaves_no_room_for_a_held_piece_moves_it_to_the_last_order() -> None:
    assert orders(laid_out(hold(CONVERSATION, 3), Remove(HER, CLOCK))) == {HOME: 0, CONTROLS: 1, CONVERSATION: 2}
    two = laid_out(hold(CONTROLS, 2), hold(CONVERSATION, 3), Remove(HER, CLOCK))
    assert orders(two) == {HOME: 0, CONVERSATION: 1, CONTROLS: 2}
