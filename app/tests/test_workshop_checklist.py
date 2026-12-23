"""Ticking and adding items (`workshop.checklist`), judged by `decide`: no version is named, so ticks of different
items both land, and each is undone while its own item is as it left it."""

import json

from ashley.workshop import rules
from ashley.workshop.checklist import items_of
from ashley.workshop.codec import decode_command, decode_effect, encode_command, encode_effect
from ashley.workshop.commands import Add, AddItem, Command, Edit, Tick, Undo
from ashley.workshop.decide import Accepted, Decision, replay
from ashley.workshop.model import HER, By, Text

RULES = rules.load()
ME = By(1)
BODY = json.dumps({"items": [{"id": 1, "text": "Flour", "done": False}, {"id": 2, "text": "Salt", "done": False}]})
ADD = Add(HER, "checklist", Text("Shopping", BODY))


def run(*commands: Command) -> list[Decision]:
    return replay((ADD, *commands), RULES)


def done(decisions: list[Decision]) -> dict[int, bool]:
    return {i.id: i.done for i in items_of(decisions[-1].state.pieces[0].text.body) or ()}


def outcome(decision: Decision) -> str:
    return "accepted" if isinstance(decision, Accepted) else decision.reason


def test_two_ticks_of_different_items_both_land_and_an_older_edit_is_stale():
    got = run(Tick(ME, 1, 1, True), Tick(ME, 1, 2, True), Edit(HER, 1, 1, Text("Shopping", BODY)))
    assert done(got) == {1: True, 2: True}
    assert outcome(got[-1]) == "stale_base"


def test_a_tick_is_undone_after_another_item_was_ticked():
    got = run(Tick(ME, 1, 1, True), Tick(ME, 1, 2, True), Undo(ME, 2))
    assert done(got) == {1: False, 2: True}


def test_a_tick_the_same_item_changed_since_is_not_undone():
    got = run(Tick(ME, 1, 1, True), Tick(ME, 1, 1, False), Undo(ME, 2))
    assert outcome(got[-1]) == "changed_since"


def test_an_edit_or_add_is_not_undone_over_a_later_tick():
    assert outcome(run(Tick(ME, 1, 1, True), Undo(ME, 1))[-1]) == "changed_since"


def test_refusals():
    assert outcome(run(Tick(ME, 1, 9, True))[-1]) == "no_such_item"
    assert outcome(run(Tick(ME, 1, 1, False))[-1]) == "already_ticked"
    assert outcome(run(AddItem(ME, 1, "  "))[-1]) == "bad_checklist"
    assert outcome(run(Add(HER, "note", Text("n", "")), Tick(ME, 2, 1, True))[-1]) == "not_checklist"


def test_an_added_item_takes_the_next_id_and_is_dropped_by_undo():
    got = run(AddItem(ME, 1, "Eggs", "Cold", "6"))
    assert done(got) == {1: False, 2: False, 3: False}
    assert done(run(AddItem(ME, 1, "Eggs"), Undo(ME, 2))) == {1: False, 2: False}


def test_the_log_reads_back_what_it_wrote():
    for decision, command in zip(run(Tick(ME, 1, 1, True), AddItem(ME, 1, "Eggs"), Undo(ME, 3))[1:],
                                 (Tick(ME, 1, 1, True), AddItem(ME, 1, "Eggs"), Undo(ME, 3))):
        assert decode_command(encode_command(command), ME) == command
        assert isinstance(decision, Accepted)
        assert decode_effect(encode_effect(decision.effect)) == decision.effect
