"""Saving pieces through `decide`: a Save and an Unsave accepted, each refusal in its stated order, a save that changes no
piece, undo both ways under the ordinary rules (and a save that never blocks undoing an edit), a save kept while the
piece is off the layout, replay from empty reproducing the saves, the codec round trip, and the newest-version walk."""

from ashley.workshop.codec import decode_command, decode_effect, encode_command, encode_effect
from ashley.workshop.commands import (Add, Archive, Command, Edit, Link, Remove, Restore, Save, Saved, Undo, Unsave,
                                      Unsaved)
from ashley.workshop.decide import Accepted, Decision, Refused, replay
from ashley.workshop.links import PieceLink
from ashley.workshop.model import HER, By, Text
from ashley.workshop.rules import Kind, Rules
from ashley.workshop.saves import newest

NOTE = Kind("note", "stored", "Note", 10)
RULES = Rules({"note": NOTE}, max_pieces=4, title_max_chars=5, recent_commands=10, undo_window=100,
              link_kinds={"version_of": "Version of"})
ALANA = By(7)


def add(title: str = "a") -> Add:
    return Add(ALANA, "note", Text(title, ""), "small")


def last(*commands: Command) -> Decision:
    return replay(commands, RULES)[-1]


def refusal(*commands: Command) -> str:
    got = last(*commands)
    assert isinstance(got, Refused), got
    return got.reason


def test_a_save_is_accepted_and_changes_no_piece() -> None:
    before = last(add("a"), add("b"))
    got = last(add("a"), add("b"), Save(ALANA, 2))
    assert isinstance(got, Accepted) and got.effect == Saved(2)
    assert got.state.pieces == before.state.pieces and got.state.saved == {2}


def test_an_unsave_takes_the_save_off() -> None:
    got = last(add(), Save(ALANA, 1), Unsave(ALANA, 1))
    assert isinstance(got, Accepted) and got.effect == Unsaved(1) and got.state.saved == frozenset()


def test_save_refusals() -> None:
    assert refusal(add(), Save(ALANA, 9)) == "no_such_piece"
    assert refusal(add(), add(), Archive(ALANA, 1), Save(ALANA, 1)) == "no_such_piece"
    assert refusal(add(), Remove(ALANA, 1), Save(ALANA, 1)) == "no_such_piece"
    assert refusal(add(), Save(ALANA, 1), Save(HER, 1)) == "already_saved"


def test_unsave_refusals() -> None:
    assert refusal(add(), Unsave(ALANA, 9)) == "no_such_piece"
    assert refusal(add(), Unsave(ALANA, 1)) == "not_saved"
    assert refusal(add(), Save(ALANA, 1), Remove(ALANA, 1), Unsave(ALANA, 1)) == "no_such_piece"


def test_a_shelved_saved_piece_can_be_unsaved_and_stays_saved_across_the_shelf() -> None:
    shelved = last(add(), add(), Save(ALANA, 1), Archive(ALANA, 1))
    assert shelved.state.saved == {1}
    assert isinstance(last(add(), add(), Save(ALANA, 1), Archive(ALANA, 1), Unsave(ALANA, 1)), Accepted)
    assert last(add(), add(), Save(ALANA, 1), Archive(ALANA, 1), Restore(ALANA, 1)).state.saved == {1}


def test_undo_of_a_save_unsaves_and_of_an_unsave_saves() -> None:
    got = last(add(), Save(ALANA, 1), Undo(ALANA, 2))
    assert isinstance(got, Accepted) and got.effect == Unsaved(1) and got.state.saved == frozenset()
    got = last(add(), Save(ALANA, 1), Unsave(ALANA, 1), Undo(HER, 3))
    assert isinstance(got, Accepted) and got.effect == Saved(1) and got.state.saved == {1}


def test_undo_of_a_save_is_changed_since_after_a_later_unsave_and_save() -> None:
    assert refusal(add(), Save(ALANA, 1), Unsave(ALANA, 1), Save(ALANA, 1), Undo(ALANA, 2)) == "changed_since"
    assert refusal(add(), Save(ALANA, 1), Undo(ALANA, 2), Undo(ALANA, 2)) == "changed_since"


def test_a_save_never_blocks_undoing_an_edit_nor_an_edit_a_save() -> None:
    edited = last(add(), Edit(ALANA, 1, 1, Text("b", "")), Save(ALANA, 1), Undo(ALANA, 2))
    assert isinstance(edited, Accepted) and edited.state.pieces[0].text.title == "a" and edited.state.saved == {1}
    saved = last(add(), Save(ALANA, 1), Edit(ALANA, 1, 1, Text("b", "")), Undo(ALANA, 2))
    assert isinstance(saved, Accepted) and saved.effect == Unsaved(1)


def test_an_undone_remove_brings_the_piece_back_saved() -> None:
    got = last(add(), add(), Save(ALANA, 1), Remove(ALANA, 1), Undo(ALANA, 4))
    assert isinstance(got, Accepted) and got.state.saved == {1}


def test_replay_from_empty_reproduces_the_saves_and_every_outcome() -> None:
    commands: list[Command] = [add(), add(), Save(ALANA, 1), Save(ALANA, 1), Save(HER, 2), Unsave(ALANA, 1),
                               Undo(ALANA, 6), Unsave(ALANA, 9), Archive(ALANA, 2), Unsave(ALANA, 2)]
    first = replay(commands, RULES)
    again = replay([decode_command(encode_command(c), c.by) for c in commands], RULES)
    assert [type(d) for d in first] == [type(d) for d in again]
    assert [d.reason for d in first if isinstance(d, Refused)] == ["already_saved", "no_such_piece"]
    assert first[-1].state.saved == again[-1].state.saved == {1}


def test_save_commands_and_effects_round_trip_the_codec() -> None:
    for command in (Save(ALANA, 3), Unsave(HER, 4)):
        assert decode_command(encode_command(command), command.by) == command
    for effect in (Saved(3), Unsaved(4)):
        assert decode_effect(encode_effect(effect)) == effect


def _versions(*pairs: tuple[int, int]) -> list[PieceLink]:
    return [PieceLink(newer, "version_of", older) for newer, older in pairs]


def test_newest_follows_a_chain_to_its_last_version() -> None:
    assert newest(1, _versions((2, 1), (3, 2)), {1, 2, 3}) == 3


def test_newest_is_the_piece_itself_with_no_later_version() -> None:
    assert newest(1, [], {1}) == 1
    assert newest(1, [PieceLink(2, "part_of", 1)], {1, 2}) == 1


def test_newest_skips_a_later_version_off_the_layout() -> None:
    assert newest(1, _versions((2, 1), (3, 2)), {1, 2}) == 2


def test_newest_on_a_branch_is_the_end_made_last() -> None:
    assert newest(1, _versions((2, 1), (5, 1)), {1, 2, 5}) == 5
    assert newest(1, _versions((2, 1), (5, 1), (7, 2)), {1, 2, 5, 7}) == 7


def test_newest_ends_on_a_cycle_at_the_piece_made_last() -> None:
    assert newest(1, _versions((2, 1), (1, 2)), {1, 2}) == 2
    assert newest(1, _versions((2, 1), (3, 2), (2, 3)), {1, 2, 3}) == 3


def test_newest_through_decide_built_links() -> None:
    state = last(add(), add(), add(), Save(ALANA, 1), Link(HER, 2, "version_of", 1), Link(HER, 3, "version_of", 2)).state
    assert newest(1, state.links, {p.id for p in state.pieces}) == 3
