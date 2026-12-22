"""The command log outlives the fields a place has had: a stored move, effect or piece that carries a `pin` or `box`
decodes and replays by its order and size alone."""

from ashley.workshop.codec import decode_command, decode_effect
from ashley.workshop.commands import Move, Moved, Removed
from ashley.workshop.decide import replay
from ashley.workshop.model import By, Piece, Place, Text
from ashley.workshop.rules import Kind, Rules

RULES = Rules({"note": Kind("note", "stored", "Note", 10)}, max_pieces=5, title_max_chars=5, recent_commands=10,
              undo_window=100)
ALANA = By(7)
STORED = {"order": 1, "pin": {"x": -40, "y": 120}, "box": {"w": 300, "h": 200}}


def test_a_stored_move_with_a_pin_and_box_replays_by_its_order() -> None:
    commands = [{"type": "add", "kind": "note", "title": "a", "body": ""},
                {"type": "add", "kind": "note", "title": "b", "body": ""},
                {"type": "move", "piece_id": 1, "place": STORED, "pin": {"x": -40, "y": 120}, "box": None},
                {"type": "undo", "seq": 3}]
    decoded = [decode_command(raw, ALANA) for raw in commands]
    assert decoded[2] == Move(ALANA, 1, Place(1))
    steps = replay(decoded, RULES)
    assert [(p.id, p.place) for p in steps[2].state.pieces] == [(2, Place(0)), (1, Place(1))]
    assert [(p.id, p.place) for p in steps[3].state.pieces] == [(1, Place(0)), (2, Place(1))]


def test_a_stored_effect_with_a_pin_and_box_decodes_without_them() -> None:
    assert decode_effect({"type": "moved", "piece_id": 1, "before": STORED, "after": {"order": 0}}) == Moved(
        1, Place(1), Place(0))
    removed = {"type": "removed", "piece": {"id": 1, "kind": "note", "title": "a", "body": "", "version": 1,
                                            "place": STORED, "changed_by": 1}}
    assert decode_effect(removed) == Removed(Piece(1, "note", Text("a", ""), 1, Place(1), 1))
