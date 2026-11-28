"""The bench's log as a screen reads it: a change of hers made in a turn carries that turn, a person's carries none."""

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from ashley import services
from ashley.api.outside_models import ActionCause
from ashley.api.workshop_models import BenchDetail
from ashley.cause import Cause
from ashley.conversations.model import Conversation, Turn
from ashley.workshop.commands import Add
from ashley.workshop.model import By, Owner, Text
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from respond_support import ALANA, SAM, Fakes, wired as wired
from test_workshop_routes import ADD, As, command, opened
from test_workshop_routes import signed_in as signed_in


def test_a_change_of_hers_carries_the_turn_it_was_made_in_and_a_persons_carries_none(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    bench = opened(alana).id
    assert command(alana, bench, ADD)[0] == 200
    hers = Add(By(None, turn=41), "note", Text("tray", "a tray"), "small")
    assert alana.portal is not None
    applied = alana.portal.call(services.get(Workshop).apply, Owner(ALANA.household_id, ALANA.id), bench, hers)
    assert applied.outcome == "accepted"
    detail = BenchDetail.model_validate(alana.get(f"/api/benches/{bench}").json())
    assert [(r.author, r.by_turn) for r in detail.recent] == [("person", None), ("ashley", 41)]


def test_a_command_an_undo_took_back_carries_the_undos_seq_and_others_none(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    bench = opened(alana).id
    assert command(alana, bench, ADD)[0] == 200
    assert command(alana, bench, {"type": "edit", "piece_id": 1, "base_version": 1, "title": "parts", "body": "M4"})[0] == 200
    assert command(alana, bench, {"type": "undo", "seq": 2})[0] == 200
    detail = BenchDetail.model_validate(alana.get(f"/api/benches/{bench}").json())
    assert [(r.seq, r.type, r.undone_by) for r in detail.recent] == [(1, "add", None), (2, "edit", 3), (3, "undo", None)]


def _her_turns(alana: TestClient, wired: Fakes, bench: int, said: tuple[Turn, ...]) -> BenchDetail:
    """The bench after one change of hers in each of the turns `said`, which sit in one conversation."""
    now = datetime(2026, 11, 1, tzinfo=UTC)
    wired.conversations.convs[1] = Conversation(1, ALANA.household_id, "brainstorm", frozenset({ALANA.id}), now, now, "open", said)
    assert alana.portal is not None
    for turn in said:
        hers = Add(By(None, turn=turn.id), "note", Text(f"note {turn.id}", "a"), "small")
        assert alana.portal.call(services.get(Workshop).apply, Owner(ALANA.household_id, ALANA.id), bench, hers).outcome == "accepted"
    return BenchDetail.model_validate(alana.get(f"/api/benches/{bench}").json())


def test_a_turn_of_hers_names_the_message_that_started_it_and_an_unprompted_one_its_cause(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    bench = opened(alana).id
    now = datetime(2026, 11, 1, tzinfo=UTC)
    said = (Turn(7, "person", ALANA.id, "  make   a parts list\nfor the tray ", now, heard="private", owner_id=ALANA.id),
            Turn(8, "household", None, "1 change", now, cause=Cause("bench", bench)),
            Turn(9, "household", None, "an old one", now))
    asks = {a.turn_id: a for a in _her_turns(alana, wired, bench, said).asks}
    assert (asks[7].by, asks[7].speaker, asks[7].excerpt, asks[7].cause) == ("person", "Alana", "make a parts list for the tray", None)
    assert (asks[8].by, asks[8].excerpt, asks[8].cause) == ("household", None, ActionCause(kind="bench", id=bench))
    assert (asks[9].by, asks[9].excerpt, asks[9].cause) == ("household", None, None)


def test_a_long_message_is_cut_to_its_first_words(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    bench = opened(alana).id
    now = datetime(2026, 11, 1, tzinfo=UTC)
    long = Turn(7, "person", ALANA.id, "word " * 60, now)
    [ask] = _her_turns(alana, wired, bench, (long,)).asks
    assert ask.excerpt is not None and ask.excerpt.endswith("…") and len(ask.excerpt) <= 91


def test_words_said_privately_to_someone_else_are_never_served_and_a_shared_message_is(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    bench = opened(alana).id
    now = datetime(2026, 11, 1, tzinfo=UTC)
    secret = "the surprise party is on friday"
    said = (Turn(7, "person", SAM.id, secret, now, heard="private", owner_id=SAM.id),
            Turn(8, "person", SAM.id, "the tray needs a lid", now, heard="shared", owner_id=SAM.id),
            Turn(9, "person", ALANA.id, "my own private ask", now, heard="private", owner_id=ALANA.id))
    served = _her_turns(alana, wired, bench, said)
    assert secret not in alana.get(f"/api/benches/{bench}").text
    assert sorted(a.turn_id for a in served.asks) == [8, 9]
    assert {a.turn_id: a.excerpt for a in served.asks} == {8: "the tray needs a lid", 9: "my own private ask"}
