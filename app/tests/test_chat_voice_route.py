"""`GET /api/chats/{chat_id}/turns/{turn_id}/voice` through the real app over a real database with the model scripted: a
message said aloud in a chat is offered `Reply.aloud`, her turn reads back `voiced` and its owner hears it; another
person, another chat, a deleted chat, a turn without a voice and one past `voice_s` are one 404."""

from collections.abc import Generator

import pytest
from ashley import services
from ashley.api.chats_models import ChatConversations
from ashley.channels import spoken
from ashley.chats.chats import Chats
from ashley.inference.inference import Inference
from ashley.inference.reply import Reply
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar
from fastapi.testclient import TestClient
from respond_support import ALANA, SAM, Fakes, wired as wired
from test_chats_talk import new_chat, signed_in as signed_in
from test_workshop_routes import As
from voice_support import FakeSpeech

SAID = Reply(spoken="Done, it is on.", text="Done! It is **on**.", aloud=True)


@pytest.fixture(autouse=True)
def unwired() -> Generator[None]:
    yield
    services.unregister(Inference)


def _said(client: TestClient, wired: Fakes, chat_id: int, reply: Reply = SAID) -> int:
    """Sends a message said aloud in the chat; the id of her turn as the chat reads it back."""
    wired.inference.script = [reply]
    assert client.post(f"/api/chats/{chat_id}/messages", json={"text": "lights on", "said_aloud": True}).status_code == 200
    return _hers(client, chat_id)[-1][0]


def _hers(client: TestClient, chat_id: int) -> list[tuple[int, bool]]:
    got = ChatConversations.model_validate(client.get(f"/api/chats/{chat_id}/conversations").json())
    return [(t.id, t.voiced) for talk in got.talks for t in talk.turns if t.author == "ashley"]


def _voice(client: TestClient, chat_id: int, turn: int) -> tuple[int, str]:
    response = client.get(f"/api/chats/{chat_id}/turns/{turn}/voice")
    return response.status_code, response.text


def test_her_answer_said_aloud_in_a_chat_is_voiced_and_its_owner_hears_it(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    chat = new_chat(alana)
    turn = _said(alana, wired, chat.id)
    assert [c.aloud for c in wired.contexts] == [True]
    assert _hers(alana, chat.id) == [(turn, True)]
    speech = FakeSpeech(audio=b"ID3-voice")
    services.register(Inference, speech)
    assert _voice(alana, chat.id, turn) == (200, "ID3-voice")
    assert speech.spoken == ["Done, it is on."]
    timed = alana.get(f"/api/chats/{chat.id}/turns/{turn}/voice?timings=1")
    assert timed.headers["content-type"].startswith("application/x-ndjson")
    assert alana.get(f"/api/chat/turns/{turn}/voice").status_code == 404, "the stream's route never held a chat's turn"


def test_anything_but_the_owners_own_voiced_turn_of_that_chat_is_one_404(signed_in: As, wired: Fakes,
                                                                         db_url: str) -> None:
    alana = signed_in(ALANA)
    chat, other = new_chat(alana), new_chat(alana, "Roof")
    turn = _said(alana, wired, chat.id)
    silent = _said(alana, wired, other.id, Reply(spoken="Sure.", text="Sure!"))
    speech = FakeSpeech(audio=b"ID3-voice")
    services.register(Inference, speech)
    missing = _voice(alana, chat.id + 100, turn)
    assert missing[0] == 404
    assert _voice(alana, other.id, turn) == missing, "a turn of another chat"
    assert _voice(alana, other.id, silent) == missing, "a turn with no voice"
    assert _voice(signed_in(SAM), chat.id, turn) == missing, "another person's chat"
    scalar(db_url, "UPDATE turns SET at = at - make_interval(secs => %s) WHERE id = %s RETURNING id",
           (spoken.load().voice_s + 1, turn))
    assert _voice(signed_in(ALANA), chat.id, turn) == missing, "past voice_s"
    scalar(db_url, "UPDATE turns SET at = now() WHERE id = %s RETURNING id", (turn,))
    assert alana.delete(f"/api/chats/{chat.id}").status_code == 204
    assert _voice(alana, chat.id, turn) == missing, "a deleted chat"
    assert speech.spoken == [], "nothing was synthesised for a turn that is not theirs to hear"


def test_a_turn_said_in_her_stream_plays_in_the_chat_that_conversation_became(signed_in: As, wired: Fakes,
                                                                              db_url: str) -> None:
    alana = signed_in(ALANA)
    wired.inference.script = [SAID]
    assert alana.post("/api/chat/messages", json={"text": "lights on", "said_aloud": True}).status_code == 200
    turn, talk = scalar(db_url, "SELECT json_build_array(id, conversation_id) FROM turns WHERE spoken IS NOT NULL")
    assert alana.portal is not None
    chat = alana.portal.call(services.get(Chats).form, ALANA.household_id, ALANA.id, talk, "Lights")
    assert _hers(alana, chat.id) == [(turn, True)]
    speech = FakeSpeech(audio=b"ID3-voice")
    services.register(Inference, speech)
    assert _voice(alana, chat.id, turn) == (200, "ID3-voice")
    missing = _voice(alana, chat.id + 100, turn)
    assert _voice(signed_in(SAM), chat.id, turn) == missing, "another person's chat"
    scalar(db_url, "UPDATE turns SET visibility = 'private', owner_id = %s WHERE id = %s RETURNING id", (SAM.id, turn))
    assert _voice(signed_in(ALANA), chat.id, turn) == missing, "said privately to another, so the chat leaves it out"
    assert speech.spoken == ["Done, it is on."]
