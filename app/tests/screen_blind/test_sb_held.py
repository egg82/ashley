"""A person's held piece on a device's screen, from the contract alone (`docs/decisions/workshop.md`, "Layout is an order,
plus a person's pin and box", and PR 322): her moves, removals, archives and undos leave a held piece's order, and a hold
and her move racing on two sites are decided one after the other."""

import asyncio
import pytest
from ashley.db.pool import PoolDatabase
from ashley.workshop import rules as workshop_rules
from ashley.workshop.commands import Add, Archive, Command, Move, Remove, Undo
from ashley.workshop.decide import Accepted, Decision, replay
from ashley.workshop.model import HER, By, Piece, Place, Text
from ashley.workshop.rules import Rules
from contract.conversations_support import run
from sb_support import CLOCK, add_device, build_workshop, env, replayed, wide_rules

ME = By(7)
RULES = wide_rules(6, 8)


def k(n: int) -> Add:
    return Add(HER, f"k{n}", Text(f"K{n}", ""), "small")


def hold(piece_id: int, order: int, held: bool = True) -> Move:
    return Move(ME, piece_id, Place(order, "small"), held=held)


FIVE: list[Command] = [k(n) for n in range(1, 6)]
"""Pieces 1 to 5 at orders 0 to 4 (a piece's id is its Add's seq)."""


def decided(*commands: Command, rules: Rules = RULES) -> list[Decision]:
    return replay(list(commands), rules)


def last(*commands: Command, rules: Rules = RULES) -> Decision:
    return decided(*commands, rules=rules)[-1]


def outcome(*commands: Command, rules: Rules = RULES) -> str:
    got = last(*commands, rules=rules)
    return "accepted" if isinstance(got, Accepted) else got.reason


def pieces(*commands: Command, rules: Rules = RULES) -> tuple[Piece, ...]:
    got = last(*commands, rules=rules)
    assert isinstance(got, Accepted), got
    return got.state.pieces


def ids(found: tuple[Piece, ...]) -> list[int]:
    assert [p.place.order for p in found] == list(range(len(found)))
    return [p.id for p in found]


def held_order(found: tuple[Piece, ...], piece_id: int) -> int:
    piece = next(p for p in found if p.id == piece_id)
    assert piece.place.held
    return piece.place.order


@pytest.mark.parametrize("command", [Move(HER, 3, Place(0, "small")), Remove(HER, 3), Archive(HER, 3)])
def test_her_move_remove_or_archive_of_a_held_piece_is_held(command: Command) -> None:
    assert outcome(*FIVE, hold(3, 2), command) == "held"


@pytest.mark.parametrize("command", [Move(ME, 3, Place(0, "small")), Remove(ME, 3), Archive(ME, 3)])
def test_a_persons_move_remove_or_archive_of_a_held_piece_is_allowed(command: Command) -> None:
    assert outcome(*FIVE, hold(3, 2), command) == "accepted"


def test_a_refused_move_of_a_held_piece_changes_nothing() -> None:
    before = pieces(*FIVE, hold(3, 2))
    got = last(*FIVE, hold(3, 2), Move(HER, 3, Place(0, "large")))
    assert got.state.pieces == before


@pytest.mark.parametrize(("piece_id", "order", "wanted"), [(1, 4, [2, 4, 3, 5, 1]), (5, 0, [5, 1, 3, 2, 4])])
def test_her_move_of_another_piece_leaves_the_held_order_and_the_free_pieces_in_their_order(
        piece_id: int, order: int, wanted: list[int]) -> None:
    got = pieces(*FIVE, hold(3, 2), Move(HER, piece_id, Place(order, "small")))
    assert ids(got) == wanted and held_order(got, 3) == 2


@pytest.mark.parametrize(("command", "wanted"), [
    (k(6), [1, 2, 3, 4, 5, 7]), (Remove(HER, 1), [2, 4, 3, 5]), (Remove(HER, 5), [1, 2, 3, 4]),
    (Remove(HER, 4), [1, 2, 3, 5]), (Archive(HER, 1), [2, 4, 3, 5]), (Archive(HER, 5), [1, 2, 3, 4])])
def test_her_add_remove_or_archive_of_a_free_piece_leaves_the_held_order(command: Command, wanted: list[int]) -> None:
    got = pieces(*FIVE, hold(3, 2), command)
    assert ids(got) == wanted and held_order(got, 3) == 2


def test_her_add_after_a_piece_held_at_the_last_order_leaves_it_there() -> None:
    got = pieces(*FIVE, hold(5, 4), k(6))
    assert ids(got) == [1, 2, 3, 4, 5, 7] and held_order(got, 5) == 4


@pytest.mark.parametrize("command", [Remove(HER, 4), Archive(HER, 4)])
def test_a_removal_that_leaves_a_held_piece_past_the_last_order_moves_it_to_the_last_order_alone(command: Command) -> None:
    before = pieces(*FIVE, hold(5, 4))
    got = pieces(*FIVE, hold(5, 4), command)
    assert ids(got) == [1, 2, 3, 5] and held_order(got, 5) == 3
    assert [(p.id, p.place) for p in got[:3]] == [(p.id, p.place) for p in before[:3]]


@pytest.mark.parametrize("undone", ["release", "move", "hold"])
def test_her_undo_that_would_move_hold_or_release_a_held_piece_is_held_and_a_persons_is_not(undone: str) -> None:
    changes: dict[str, list[Command]] = {
        "release": [hold(3, 2)],
        "move": [hold(3, 2), Move(ME, 3, Place(2, "large"))],
        "hold": [hold(3, 2), hold(3, 2, held=False)]}
    steps = [*FIVE, *changes[undone]]
    target = len(steps)
    assert outcome(*steps, Undo(HER, target)) == "held"
    assert outcome(*steps, Undo(ME, target)) == "accepted"


def test_a_hold_on_a_bench_with_a_layout_is_bad_place() -> None:
    bench = workshop_rules.load()
    assert bench.layout is not None
    note = Add(ME, "note", Text("a", ""), "small")
    assert outcome(note, hold(1, 0), rules=bench) == "bad_place"
    assert outcome(note, Move(ME, 1, Place(0, "small")), rules=bench) == "accepted"


def test_two_held_pieces_cannot_share_an_order() -> None:
    assert outcome(*FIVE, hold(3, 2), hold(4, 2)) == "bad_place"
    assert outcome(*FIVE, hold(3, 2), hold(4, 3)) == "accepted"
    got = pieces(*FIVE, hold(3, 2), hold(4, 3))
    assert held_order(got, 3) == 2 and held_order(got, 4) == 3


def test_a_hold_and_her_move_of_the_same_piece_on_two_sites_are_decided_one_after_the_other(db_url: str) -> None:
    async def scenario() -> None:
        async with env(db_url) as e:
            site_b = PoolDatabase(db_url)
            await site_b.open()
            other = build_workshop(site_b)
            try:
                w, seen = e.world, set[str]()
                for n in range(12):
                    device = add_device(db_url, w.home, f"racer{n}", f"room{n}")
                    await e.workshop.apply_screen(w.home, device, Move(By(w.alana.person_id), CLOCK, Place(0, "small")))
                    held, hers = await asyncio.gather(
                        e.workshop.apply_screen(w.home, device, Move(By(w.alana.person_id), CLOCK, Place(0, "small"), held=True)),
                        other.apply_screen(w.home, device, Move(HER, CLOCK, Place(2, "small"))))
                    assert held.outcome == "accepted"
                    assert hers.outcome in ("accepted", "held")
                    seen.add(f"{'hold first' if held.seq < hers.seq else 'move first'}:{hers.outcome}")
                    assert (hers.outcome == "held") == (held.seq < hers.seq), (held, hers)
                    view = await e.workshop.screen(w.home, device)
                    clock = next(p for p in view.pieces if p.id == CLOCK)
                    assert clock.place.held and clock.place.order == 0
                    assert replayed(db_url, device)[0] == view.pieces
                assert seen <= {"hold first:held", "move first:accepted"}
            finally:
                await site_b.close()

    run(scenario(), 60.0)
