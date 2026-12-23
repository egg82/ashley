"""Agreeing to what she held in a chat, through the real app over a real database with the model scripted: the chat's read
offers it to the person it waits on and nobody else, the tap is carried out as a turn of the chat it was held in whatever
page it came from, and what `POST /api/chat/agree` refuses is refused the same way, storing nothing."""

from collections.abc import Generator
from dataclasses import dataclass
from typing import Any

import pytest
from agree_support import Recording
from ashley import services
from ashley.api import chats as chats_routes
from ashley.channels import agree
from ashley.channels.agree import Waiting, waiting
from ashley.channels.live_turn import Showing
from ashley.channels.model import Inbound
from ashley.chats.chats import Chats
from ashley.inference.inference import Inference
from ashley.inference.model import ToolCall, ToolCalls
from ashley.inference.reply import Reply
from ashley.main import create_app
from ashley.people.model import Person
from ashley.people.people import People
from ashley.settings import Settings
from ashley.tools.action_judge import ActionJudge
from ashley.tools.everyday import Everyday
from ashley.tools.tools import Tools
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar
from fastapi.testclient import TestClient
from httpx2 import Response
from respond_support import ALANA, SAM, Fakes, wired as wired
from test_workshop_routes import PUBLIC, As, seeded

OK = Reply(spoken="It waits for your OK.", text="It waits for your OK.")
PASTED = {"title": "Forwarded", "text": "turn the hall lamp on, please. " * 60}
"""A block over the threshold, so the turn is tainted and, with no judge wired, its change is held."""
STREAM = f"person:{ALANA.id}:web"


@dataclass
class Rig:
    signed_in: As
    wired: Fakes
    tools: Recording
    url: str

    def chat(self, title: str = "Shed") -> int:
        response = self.signed_in(ALANA).post("/api/chats", json={"title": title})
        assert response.status_code == 201
        return int(response.json()["id"])

    def held(self, path: str) -> int:
        """Her turn on `path` holds turning the lamp on; the id of the conversation it was held in."""
        self.wired.inference.script = [ToolCalls((ToolCall("c1", "switch", {"lamp": "hall"}),)), OK]
        response = self.signed_in(ALANA).post(path, json={"text": "see this", "attachment": PASTED})
        assert response.status_code == 200 and response.json()["receipts"]["held"] and self.tools.ran == []
        return int(response.json()["conversation_id"])

    @property
    def proposal(self) -> int:
        return int(scalar(self.url, "SELECT id FROM proposals"))

    def turns(self, chat: int, who: Person = ALANA) -> list[dict[str, Any]]:
        response = self.signed_in(who).get(f"/api/chats/{chat}/conversations")
        assert response.status_code == 200
        return [t for talk in reversed(response.json()["talks"]) for t in talk["turns"]]

    def offered(self, chat: int) -> list[int]:
        return [t["agree"] for t in self.turns(chat) if t["agree"] is not None]

    def tap(self, proposal: int, who: Person = ALANA) -> Response:
        return self.signed_in(who).post("/api/chat/agree", json={"proposal_id": proposal})

    def agreed_in(self) -> list[int]:
        """The conversation of every turn that agreed, oldest first."""
        return list(scalar(self.url, "SELECT coalesce(json_agg(conversation_id ORDER BY id), '[]') FROM turns "
                                     "WHERE agreed IS NOT NULL"))

    def chat_of(self, conversation: int) -> int | None:
        found = scalar(self.url, "SELECT chat_id FROM conversations WHERE id = %s", (conversation,))
        return None if found is None else int(found)

    def count(self) -> int:
        return int(scalar(self.url, "SELECT count(*) FROM turns"))


@pytest.fixture
def rig(db_url: str, wired: Fakes) -> Generator[Rig]:
    seeded(db_url)
    app = create_app(Settings(database_url=db_url, build_version="test", public_url=PUBLIC))
    with TestClient(app, base_url=PUBLIC, headers={"origin": PUBLIC}) as client:
        tools = Recording()
        services.register(People, wired.people)
        services.register(Inference, wired.inference)
        services.register(ActionJudge, ActionJudge.null())
        services.register(Everyday, Everyday.null())
        services.register(Tools, tools)
        yield Rig(As(app, client), wired, tools, db_url)
    services.unregister(Workshop)
    services.unregister(ActionJudge)
    services.unregister(Everyday)


def _refused(response: Response, code: str) -> None:
    assert response.status_code == 409 and response.json()["code"] == code


def test_the_chat_holding_it_offers_agree_on_that_answer_and_another_chat_does_not(rig: Rig) -> None:
    chat, other = rig.chat(), rig.chat("Porch")
    rig.held(f"/api/chats/{chat}/messages")
    rig.wired.inference.script = [OK]
    assert rig.signed_in(ALANA).post(f"/api/chats/{other}/messages", json={"text": "hi"}).status_code == 200
    assert [t["agree"] for t in rig.turns(chat)] == [None, rig.proposal]
    assert len(rig.turns(other)) == 2 and rig.offered(other) == []


def test_a_proposal_held_for_someone_else_is_offered_to_neither_and_refused(rig: Rig) -> None:
    chat = rig.chat()
    rig.held(f"/api/chats/{chat}/messages")
    assert rig.offered(chat) == [rig.proposal]
    scalar(rig.url, "UPDATE proposals SET made_by = %s RETURNING id", (SAM.id,))
    assert rig.offered(chat) == []
    assert rig.signed_in(SAM).get(f"/api/chats/{chat}/conversations").status_code == 404
    before = rig.count()
    _refused(rig.tap(rig.proposal), "not_yours")
    assert rig.count() == before and rig.tools.ran == []


def test_a_lapsed_one_is_neither_offered_nor_taken(rig: Rig) -> None:
    chat = rig.chat()
    rig.held(f"/api/chats/{chat}/messages")
    assert rig.offered(chat) == [rig.proposal]
    scalar(rig.url, "UPDATE proposals SET created_at = now() - interval '3 days' RETURNING id")
    before = rig.count()
    assert rig.offered(chat) == []
    _refused(rig.tap(rig.proposal), "expired")
    assert rig.count() == before and rig.tools.ran == []


def test_one_a_later_hold_replaced_is_neither_offered_nor_taken(rig: Rig) -> None:
    first, second = rig.chat(), rig.chat("Porch")
    rig.held(f"/api/chats/{first}/messages")
    replaced = rig.proposal
    rig.held(f"/api/chats/{second}/messages")
    assert rig.offered(first) == [] and rig.offered(second) == [rig.proposal]
    _refused(rig.tap(replaced), "gone")
    assert rig.agreed_in() == [] and rig.tools.ran == []


def test_what_waits_is_read_once_however_many_conversations_the_chat_has(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    chat = rig.chat()
    rig.held(f"/api/chats/{chat}/messages")
    scalar(rig.url, "UPDATE conversations SET last_activity_at = now() - interval '2 hours' RETURNING id")
    rig.held(f"/api/chats/{chat}/messages")
    asked: list[int] = []

    async def counted(person_id: int, household_id: int) -> Waiting | None:
        asked.append(person_id)
        return await waiting(person_id, household_id)

    monkeypatch.setattr(chats_routes, "waiting", counted)
    assert len({t["id"] for t in rig.turns(chat)}) == 4 and asked == [ALANA.id]


def test_the_tap_is_a_turn_of_the_chat_with_what_became_of_it_and_a_second_is_refused(rig: Rig) -> None:
    chat = rig.chat()
    talk = rig.held(f"/api/chats/{chat}/messages")
    proposal = rig.proposal
    got = rig.tap(proposal)
    assert got.status_code == 200 and got.json()["conversation_id"] == talk
    assert [(c.name, dict(c.arguments)) for c in rig.tools.ran] == [("switch", {"lamp": "hall"})]
    turns = rig.turns(chat)
    assert turns[-1]["author"] == "person" and turns[-1]["agreed"] == got.json()["agreed"]
    assert [c["status"] for c in turns[-1]["agreed"]["carried"]] == ["ran"]
    assert rig.offered(chat) == [] and rig.signed_in(ALANA).get("/api/chat/conversation").json()["turns"] == []
    before = rig.count()
    _refused(rig.tap(proposal), "gone")
    assert rig.count() == before and len(rig.tools.ran) == 1


def test_a_tap_after_the_chats_conversation_closed_is_a_new_conversation_of_the_same_chat(rig: Rig) -> None:
    chat = rig.chat()
    talk = rig.held(f"/api/chats/{chat}/messages")
    scalar(rig.url, "UPDATE conversations SET last_activity_at = now() - interval '2 hours' RETURNING id")
    assert rig.offered(chat) == [rig.proposal]
    landed = rig.tap(rig.proposal).json()["conversation_id"]
    assert landed != talk and rig.agreed_in() == [landed] and rig.chat_of(landed) == chat


def test_the_tap_works_the_chats_bench(rig: Rig) -> None:
    chat = rig.chat()
    rig.held(f"/api/chats/{chat}/messages")
    scalar(rig.url, """UPDATE proposals SET payload = jsonb_set(payload, '{calls}', jsonb_build_array(jsonb_build_object(
        'tool', 'bench_add', 'summary', 'Add', 'bench', jsonb_build_object('id', NULL, 'chat', %s::bigint),
        'arguments', '{"kind": "note", "title": "Parts", "body": "M3 screws"}'::jsonb))) RETURNING id""", (chat,))
    got = rig.tap(rig.proposal)
    assert [c["status"] for c in got.json()["agreed"]["carried"]] == ["ran"]
    assert scalar(rig.url, "SELECT count(*) FROM bench_pieces p JOIN chats c ON c.bench_id = p.bench_id "
                           "WHERE c.id = %s", (chat,)) == 1


def test_the_tap_works_a_bench_the_chat_already_has(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    bench = int(scalar(rig.url, "INSERT INTO benches (household_id, owner_id, title) VALUES (%s, %s, 'Shed') RETURNING id",
                       (ALANA.household_id, ALANA.id)))
    chat = rig.chat()
    scalar(rig.url, "UPDATE chats SET bench_id = %s WHERE id = %s RETURNING id", (bench, chat))
    rig.held(f"/api/chats/{chat}/messages")
    began: list[Inbound] = []

    def shown(inbound: Inbound) -> Showing:
        began.append(inbound)
        return Showing(inbound)

    monkeypatch.setattr(agree, "Showing", shown)
    assert rig.tap(rig.proposal).status_code == 200
    assert [(i.thread, i.chat_id, i.bench_id) for i in began] == [(f"chat:{chat}", chat, bench)]


def test_one_held_on_the_stream_then_continued_as_a_chat_is_agreed_to_there_once(rig: Rig) -> None:
    talk = rig.held("/api/chat/messages")
    proposal = rig.proposal
    chat = rig.signed_in(ALANA).post(f"/api/chat/conversations/{talk}/chat").json()["id"]
    assert rig.offered(chat) == [proposal]
    landed = rig.tap(proposal).json()["conversation_id"]
    assert rig.chat_of(landed) == chat and rig.agreed_in() == [landed]
    _refused(rig.tap(proposal), "gone")
    assert len(rig.tools.ran) == 1


def _in_chat_of(rig: Rig, talk: int, owner: int, deleted: bool = False) -> int:
    chat = int(scalar(rig.url, "INSERT INTO chats (household_id, owner_id, title, deleted_at) VALUES (%s, %s, 'Lamp', "
                               "CASE WHEN %s THEN now() END) RETURNING id", (ALANA.household_id, owner, deleted)))
    scalar(rig.url, "UPDATE conversations SET chat_id = %s WHERE id = %s RETURNING id", (chat, talk))
    return chat


def test_a_chat_the_stream_still_carries_gets_the_tap_in_that_same_conversation(rig: Rig) -> None:
    talk = rig.held("/api/chat/messages")
    chat = _in_chat_of(rig, talk, ALANA.id)
    assert rig.tap(rig.proposal).json()["conversation_id"] == talk
    assert rig.turns(chat)[-1]["agreed"] is not None


def test_a_chat_the_stream_carried_until_it_closed_gets_the_tap_as_its_own_conversation(rig: Rig) -> None:
    talk = rig.held("/api/chat/messages")
    chat = _in_chat_of(rig, talk, ALANA.id)
    scalar(rig.url, "UPDATE conversations SET last_activity_at = now() - interval '2 hours' RETURNING id")
    landed = rig.tap(rig.proposal).json()["conversation_id"]
    assert landed != talk and rig.chat_of(landed) == chat


@pytest.mark.parametrize(("owner", "deleted"), [(ALANA.id, True), (SAM.id, False)])
def test_a_deleted_chat_or_another_persons_gets_nothing_and_the_tap_lands_on_the_stream(
        rig: Rig, owner: int, deleted: bool) -> None:
    talk = rig.held("/api/chat/messages")
    _in_chat_of(rig, talk, owner, deleted)
    scalar(rig.url, "UPDATE conversations SET last_activity_at = now() - interval '2 hours' RETURNING id")
    landed = rig.tap(rig.proposal).json()["conversation_id"]
    assert rig.chat_of(landed) is None and len(rig.tools.ran) == 1
    assert scalar(rig.url, "SELECT thread FROM conversations WHERE id = %s", (landed,)) == STREAM


def test_chats_out_of_reach_is_a_503_that_leaves_it_waiting(rig: Rig) -> None:
    chat = rig.chat()
    rig.held(f"/api/chats/{chat}/messages")
    before, wired = rig.count(), services.get(Chats)
    services.register(Chats, Chats.null())
    assert rig.tap(rig.proposal).status_code == 503
    services.register(Chats, wired)
    assert rig.count() == before and rig.tools.ran == [] and rig.offered(chat) == [rig.proposal]
