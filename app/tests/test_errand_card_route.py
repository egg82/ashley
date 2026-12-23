"""`GET /api/work/errands/{kind}/{id}` through the real app and a real database, written from the response model
(`ashley.api.errand_card_models`) and the issue's contract: the asker reads their errand's card, anyone else gets the
same 404 as for an id that does not exist, a pruned first check sets `earlier_pruned` and leaves the rest, and each
check carries its own steps (Undo as the actions record says), notes and cited cards."""

import asyncio
import json
from datetime import UTC, datetime, timedelta

from ashley.api.errand_card_models import ErrandCard
from ashley.senses.proposal_payloads import ReminderSchedule, encode
from ashley.senses.wakes import Reminder
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, scalar
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb
from test_errand_identity import three_checks
from test_wakes_postgres import store
from test_work_route import ASK, BRIEF, World, client as client, errand, world as world


def card_url(kind: str, errand_id: int) -> str:
    return f"/api/work/errands/{kind}/{errand_id}"


def read(client: TestClient, kind: str, errand_id: int) -> ErrandCard:
    r = client.get(card_url(kind, errand_id))
    assert r.status_code == 200, r.text
    return ErrandCard.model_validate(r.json())


def answer(w: World, wake_id: int, shown: list[dict[str, str]], text: str = "Done.") -> int:
    """The household's turn for check `wake_id` and her answer to it, citing `shown`; the person turn's id."""
    asked = int(scalar(w.url, "INSERT INTO turns (conversation_id, household_id, author, text, visibility, source) "
                              "VALUES (%s, %s, 'household', 'Errand check', 'shared', %s) RETURNING id",
                       (w.conversation, w.home, f"wake:{wake_id}")))
    scalar(w.url, "INSERT INTO turns (conversation_id, household_id, author, text, visibility, answers, shown) "
                  "VALUES (%s, %s, 'ashley', %s, 'shared', %s, %s) RETURNING id",
           (w.conversation, w.home, text, asked, Jsonb(shown)))
    return asked


def did(w: World, who: int, check: int, summary: str, undo: bool = True, undone: bool = False,
        kind: str = "open_errand") -> int:
    return int(scalar(w.url, "INSERT INTO outside_actions (household_id, person_id, conversation_id, turn_id, tool, summary, "
                             "tier, decision, at, label, cause_kind, cause_id, undo_kind, undo_ref, undone_at, undone_by, "
                             "undone_how) VALUES (%s, %s, 1, 1, 'light', %s, 'runs', 'run', now(), 'Did it', %s, %s, "
                             "%s, %s, CASE WHEN %s THEN now() END, CASE WHEN %s THEN %s END, CASE WHEN %s THEN 'undone' END) "
                             "RETURNING id",
                      (w.home, who, summary, kind, check, "reminder_cancel" if undo else None, "7" if undo else None,
                       undone, undone, who, undone)))


def three(w: World) -> tuple[int, int, int]:
    async def go() -> tuple[int, int, int]:
        async with store(w.url) as wakes:
            return await three_checks(wakes, w)
    return asyncio.run(go())


def test_the_asker_reads_the_whole_errand_with_each_check_beside_what_it_did(world: World, client: TestClient) -> None:
    first, second, third = three(world)
    one = did(world, world.alana, first, "Turned on the porch light")
    two = did(world, world.alana, first, "Wrote the note", undo=False)
    three_ = did(world, world.alana, second, "Dimmed the bedroom light", undone=True)
    answer(world, first, [{"kind": "printer", "ref": "p1"}])
    answer(world, second, [{"kind": "fact", "ref": "12"}, {"kind": "person", "ref": "3"}])
    card = read(client, "open_errand", first)
    assert (card.kind, card.id, card.understood, card.state, card.told_at) == ("open_errand", first, BRIEF, None, None)
    assert card.until_local is not None and len(card.until_local) == len("2026-11-28T09:00")
    assert [c.id for c in card.errand_checks] == [first, second, third] and not card.earlier_pruned
    assert [c.notes for c in card.errand_checks] == ["tried the lights", "then the music", None]
    assert [[s.id for s in c.errand_steps] for c in card.errand_checks] == [[one, two], [three_], []]
    assert [c.told for c in card.errand_checks] == [True, True, False]
    assert [[(b.kind, b.ref) for b in c.brought_up] for c in card.errand_checks] == [
        [("printer", "p1")], [("fact", "12"), ("person", "3")], []]
    assert card.for_you == []


def test_a_step_offers_undo_as_the_actions_record_says(world: World, client: TestClient) -> None:
    first, second, _ = three(world)
    can = did(world, world.alana, first, "Turned on the porch light")
    cannot = did(world, world.alana, first, "Sent the note", undo=False)
    taken = did(world, world.alana, second, "Dimmed the bedroom light", undone=True)
    steps = {s.id: s for c in read(client, "open_errand", first).errand_checks for s in c.errand_steps}
    assert {i: s.can_undo for i, s in steps.items()} == {can: True, cannot: False, taken: False}
    undone = steps[taken].undone
    assert undone is not None and undone.how == "undone"
    assert steps[can].undone is None


def test_another_persons_errand_and_an_unknown_one_are_the_same_404(world: World, client: TestClient) -> None:
    async def sams() -> int:
        async with store(world.url) as wakes:
            return await wakes.schedule(Reminder(world.home, world.sam, world.sam, BRIEF, datetime.now(UTC) + timedelta(hours=1),
                                                 None, ends_at=datetime.now(UTC) + timedelta(hours=5)))
    theirs = asyncio.run(sams())
    other = errand(world, world.sam, "done")
    mine = errand(world, world.alana, "done")
    refused = [client.get(card_url("open_errand", theirs)), client.get(card_url("errand", other)),
               client.get(card_url("open_errand", 987654)), client.get(card_url("errand", 987654))]
    assert [r.status_code for r in refused] == [404] * 4
    assert len({json.dumps(r.json(), sort_keys=True) for r in refused}) == 1 and refused[0].json()["code"] == "not_found"
    assert client.get(card_url("errand", mine)).status_code == 200


def test_a_standing_errand_is_not_served_and_an_open_ones_id_is_not_a_one_shots(world: World, client: TestClient) -> None:
    first, _, _ = three(world)
    assert client.get(card_url("standing_errand", first)).status_code == 422
    wrong = client.get(card_url("errand", first))
    assert wrong.status_code == 404 and wrong.json()["code"] == "not_found"


def test_a_pruned_first_check_is_flagged_and_the_errand_is_still_found_by_its_id(world: World, client: TestClient) -> None:
    first, second, third = three(world)
    scalar(world.url, "DELETE FROM wakes WHERE id = %s RETURNING id", (first,))
    card = read(client, "open_errand", first)
    assert card.earlier_pruned
    assert [c.id for c in card.errand_checks] == [second, third]


def test_a_one_shot_errand_carries_its_words_and_when_it_was_told(world: World, client: TestClient) -> None:
    told = errand(world, world.alana, "done", told=True)
    waiting = errand(world, world.alana, "running")
    card = read(client, "errand", told)
    assert (card.kind, card.id, card.asked_words, card.state, card.errand_checks, card.earlier_pruned) == (
        "errand", told, ASK, "done", [], False)
    assert card.told_at is not None and card.understood is None and card.until_local is None
    running = read(client, "errand", waiting)
    assert running.state == "running" and running.told_at is None


def told_errand(w: World, channel: str | None, place: str | None, chat_of: int | None = None) -> int:
    """A done errand of Alana's told in a new conversation on `channel` at `place`, in a chat of `chat_of`'s when given."""
    chat = None if chat_of is None else int(scalar(w.url, "INSERT INTO chats (household_id, owner_id, title) "
                                                          "VALUES (%s, %s, 'Bins') RETURNING id", (w.home, chat_of)))
    where = int(scalar(w.url, "INSERT INTO conversations (household_id, kind, channel, place, chat_id) "
                              "VALUES (%s, 'chat', %s, %s, %s) RETURNING id", (w.home, channel, place, chat)))
    made = errand(w, w.alana, "done", told=True)
    scalar(w.url, "UPDATE errands SET told_conversation_id = %s WHERE id = %s RETURNING id", (where, made))
    return made


def test_a_card_says_where_it_was_told_and_opens_only_the_askers_own_live_chat(world: World, client: TestClient) -> None:
    in_chat = told_errand(world, "web", None, chat_of=world.alana)
    at_speaker = told_errand(world, "voice", "kitchen")
    in_sams = told_errand(world, "web", None, chat_of=world.sam)
    chat = read(client, "errand", in_chat).told_in
    assert chat is not None and (chat.channel, chat.place) == ("web", None)
    assert chat.chat_id == scalar(world.url, "SELECT max(c.chat_id) FROM conversations c JOIN chats h ON h.id = c.chat_id "
                                             "WHERE h.owner_id = %s", (world.alana,))
    spoken = read(client, "errand", at_speaker).told_in
    assert spoken is not None and (spoken.channel, spoken.place, spoken.chat_id) == ("voice", "kitchen", None)
    others = read(client, "errand", in_sams).told_in
    assert others is not None and others.chat_id is None
    scalar(world.url, "UPDATE chats SET deleted_at = now() WHERE owner_id = %s RETURNING id", (world.alana,))
    deleted = read(client, "errand", in_chat).told_in
    assert deleted is not None and deleted.chat_id is None


def test_one_told_with_no_place_kept_and_one_not_told_name_none(world: World, client: TestClient) -> None:
    before = read(client, "errand", errand(world, world.alana, "done", told=True))
    waiting = read(client, "errand", errand(world, world.alana, "done"))
    assert before.told_at is not None and before.told_in is None
    assert waiting.told_at is None and waiting.told_in is None


def test_a_proposal_made_in_a_check_turn_is_for_you_and_one_made_elsewhere_is_not(world: World, client: TestClient) -> None:
    first, second, _ = three(world)
    in_check = answer(world, second, [])
    topic, stored = encode(ReminderSchedule(Reminder(world.home, world.alana, world.alana, "Water the ferns",
                                                     datetime.now(UTC) + timedelta(days=1), None)))
    ids = [int(scalar(world.url, "INSERT INTO proposals (household_id, made_by, conversation_id, turn_id, topic, payload, "
                                 "created_at) VALUES (%s, %s, %s, %s, %s, %s, now()) RETURNING id",
                      (world.home, world.alana, world.conversation, turn, topic, Jsonb(stored))))
           for turn in (in_check, 99999)]
    card = read(client, "open_errand", first)
    assert [p.id for p in card.for_you] == [ids[0]]
    assert card.for_you[0].conversation_id == world.conversation and card.for_you[0].can_tap is False


def test_an_errands_step_older_than_five_hundred_newer_actions_is_still_on_its_card(world: World, client: TestClient) -> None:
    first, _, _ = three(world)
    old = did(world, world.alana, first, "Turned on the porch light")
    assert scalar(world.url, "WITH made AS (INSERT INTO outside_actions (household_id, person_id, conversation_id, turn_id, "
                             "tool, summary, tier, decision, at, label) SELECT %s, %s, 1, 1, 'light', 'Other', 'runs', 'run', "
                             "now() + make_interval(secs => n), 'Did it' FROM generate_series(1, 501) AS n RETURNING id) "
                             "SELECT count(*) FROM made", (world.home, world.alana)) == 501
    card = read(client, "open_errand", first)
    assert [[s.id for s in c.errand_steps] for c in card.errand_checks][0] == [old]


def test_a_one_shot_errands_card_lists_what_its_run_changed_with_undo(world: World, client: TestClient) -> None:
    done = errand(world, world.alana, "done")
    other = errand(world, world.alana, "done")
    can = did(world, world.alana, done, "Put milk on the Groceries list", kind="errand")
    cannot = did(world, world.alana, done, "Wrote the note", undo=False, kind="errand")
    did(world, world.alana, other, "Not this one", kind="errand")
    did(world, world.alana, done, "An open errand's step with the same id", kind="open_errand")
    card = read(client, "errand", done)
    assert [(s.id, s.can_undo) for s in card.errand_steps] == [(can, True), (cannot, False)]
    assert read(client, "open_errand", three(world)[0]).errand_steps == []
