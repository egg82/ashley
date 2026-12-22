"""Talking in a chat and the stream forming one, through the real app over a real database with the model scripted: a
message lands on the chat's thread in a conversation of the chat, continuing after it closed opens another of the same
chat, her first piece makes the chat's one unlisted bench, and a stream turn forms a chat only when it added a piece."""

from collections.abc import Generator
from dataclasses import replace

import pytest
from ashley import services
from ashley.api.chats_models import ChatSummary
from ashley.channels import chat_turns
from ashley.channels.checkpoint import dumps, loads
from ashley.conversations.inflight import InFlight
from ashley.inference.inference import Inference
from ashley.inference.model import ToolCall, ToolCalls
from ashley.inference.reply import Reply
from ashley.main import create_app
from ashley.people.people import People
from ashley.settings import Settings
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar
from fastapi.testclient import TestClient
from inflight_blind.ifb_checkpoint_support import checkpoint
from respond_support import ALANA, SAM, Fakes, wired as wired
from test_workshop_routes import PUBLIC, As, seeded

OK = Reply(spoken="Done.", text="Done.")


@pytest.fixture
def signed_in(db_url: str, wired: Fakes) -> Generator[As]:
    seeded(db_url)
    app = create_app(Settings(database_url=db_url, build_version="test", public_url=PUBLIC))
    with TestClient(app, base_url=PUBLIC, headers={"origin": PUBLIC}) as client:
        services.register(People, wired.people)
        services.register(InFlight, InFlight.null())
        services.register(Inference, wired.inference)
        yield As(app, client)
    services.unregister(Workshop)


def new_chat(client: TestClient, title: str = "Shed plans") -> ChatSummary:
    response = client.post("/api/chats", json={"title": title})
    assert response.status_code == 201
    return ChatSummary.model_validate(response.json())


def _adds(title: str) -> ToolCalls:
    return ToolCalls((ToolCall(f"add-{title}", "bench_add", {"kind": "note", "title": title, "body": "M3 screws"}),))


def _conversations(url: str, thread: str) -> list[tuple[int, int | None]]:
    got = scalar(url, "SELECT coalesce(json_agg(json_build_array(id, chat_id) ORDER BY id), '[]') FROM conversations "
                      "WHERE thread = %s", (thread,))
    return [(i, c) for i, c in got]


def _chats(url: str) -> list[tuple[int, str, int | None]]:
    got = scalar(url, "SELECT coalesce(json_agg(json_build_array(id, title, bench_id) ORDER BY id), '[]') FROM chats")
    return [(i, t, b) for i, t, b in got]


def test_a_message_in_a_chat_lands_on_its_thread_in_a_conversation_of_the_chat(signed_in: As, wired: Fakes,
                                                                                db_url: str) -> None:
    alana = signed_in(ALANA)
    chat = new_chat(alana)
    wired.inference.script = [Reply(spoken="Sure.", text="Sure!")]
    response = alana.post(f"/api/chats/{chat.id}/messages", json={"text": "what screws"})
    assert response.status_code == 200 and response.json()["body"] == "Sure!"
    [(conversation, chat_id)] = _conversations(db_url, f"chat:{chat.id}")
    assert chat_id == chat.id and response.json()["conversation_id"] == conversation


def test_continuing_a_chat_after_its_conversation_closed_is_a_new_conversation_of_the_same_chat(
        signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    chat = new_chat(alana)
    wired.inference.script = [OK, OK]
    assert alana.post(f"/api/chats/{chat.id}/messages", json={"text": "first"}).status_code == 200
    scalar(db_url, "UPDATE conversations SET last_activity_at = now() - interval '30 days' RETURNING id")
    assert alana.post(f"/api/chats/{chat.id}/messages", json={"text": "again"}).status_code == 200
    got = _conversations(db_url, f"chat:{chat.id}")
    assert len(got) == 2 and {c for _, c in got} == {chat.id}


def test_her_first_piece_in_a_chat_makes_its_one_unlisted_bench_and_the_next_piece_goes_on_it(
        signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    chat = new_chat(alana, "Shed plans")
    wired.inference.script = [_adds("parts"), OK, _adds("cuts"), OK]
    assert alana.post(f"/api/chats/{chat.id}/messages", json={"text": "list the parts"}).status_code == 200
    [(_, _, bench)] = _chats(db_url)
    assert bench is not None
    assert alana.post(f"/api/chats/{chat.id}/messages", json={"text": "and the cuts"}).status_code == 200
    assert scalar(db_url, "SELECT json_agg(json_build_array(id, title, listed)) FROM benches") == [
        [bench, "Shed plans", False]]
    assert scalar(db_url, "SELECT count(*) FROM bench_pieces WHERE bench_id = %s", (bench,)) == 2


def test_a_stream_turn_that_added_a_piece_forms_one_chat_titled_as_its_bench(signed_in: As, wired: Fakes,
                                                                              db_url: str) -> None:
    alana = signed_in(ALANA)
    opens = ToolCalls((ToolCall("open", "open_bench", {"title": "Porch lamp"}),))
    wired.inference.script = [opens, _adds("wiring"), OK, _adds("bulbs"), OK]
    first = alana.post("/api/chat/messages", json={"text": "plan the porch lamp"})
    assert first.status_code == 200
    assert alana.post("/api/chat/messages", json={"text": "and the bulbs"}).status_code == 200
    [(chat, title, bench)] = _chats(db_url)
    assert (title, bench) == ("Porch lamp", None)
    assert _conversations(db_url, f"person:{ALANA.id}:web") == [(first.json()["conversation_id"], chat)]


def test_a_stream_turn_that_made_nothing_forms_no_chat(signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    wired.inference.script = [OK]
    assert alana.post("/api/chat/messages", json={"text": "lights off"}).status_code == 200
    assert _chats(db_url) == []


def test_someone_elses_chat_takes_no_message(signed_in: As, wired: Fakes, db_url: str) -> None:
    chat = new_chat(signed_in(ALANA))
    response = signed_in(SAM).post(f"/api/chats/{chat.id}/messages", json={"text": "hi"})
    assert response.status_code == 404 and response.json()["code"] == "not_found"
    assert _conversations(db_url, f"chat:{chat.id}") == []


def test_a_resumed_chat_turn_keeps_its_chat() -> None:
    inbound = chat_turns.on_chat(1, 2, 7, None, "hi")
    assert loads(dumps(replace(checkpoint(), inbound=inbound))).inbound == inbound
