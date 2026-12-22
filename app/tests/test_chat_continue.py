"""Continuing an exchange as a chat, through the real app over a real database with the model scripted: the chat
formed, who gets a 404, and where what is said next lands, in the new chat and on the stream."""

from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor

import pytest
from ashley import services
from ashley.api.chats_models import ChatSummary
from ashley.inference.inference import Inference
from ashley.inference.model import Prompt
from ashley.conversations.inflight import InFlight
from ashley.main import create_app
from ashley.people.people import People
from ashley.settings import Settings
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar
from fastapi.testclient import TestClient
from httpx2 import Response
from respond_support import ALANA, SAM, Fakes, wired as wired
from test_chats_talk import OK
from test_workshop_routes import PUBLIC, As, seeded

STREAM = f"person:{ALANA.id}:web"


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


def _said(client: TestClient, wired: Fakes, text: str, path: str = "/api/chat/messages") -> int:
    wired.inference.script = [OK]
    response = client.post(path, json={"text": text})
    assert response.status_code == 200
    return int(response.json()["conversation_id"])


def _continue(client: TestClient, conversation: int) -> Response:
    return client.post(f"/api/chat/conversations/{conversation}/chat")


def _refused(response: Response) -> None:
    assert response.status_code == 404 and response.json()["code"] == "not_found"


def _chat_of(url: str, conversation: int) -> int | None:
    found = scalar(url, "SELECT chat_id FROM conversations WHERE id = %s", (conversation,))
    return None if found is None else int(found)


def _chats(url: str) -> int:
    return int(scalar(url, "SELECT count(*) FROM chats"))


def _heard(prompt: Prompt) -> str:
    return repr(prompt.messages)


def test_an_exchange_becomes_a_loose_chat_titled_by_the_persons_words_and_asking_again_answers_it(
        signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    talk = _said(alana, wired, "  how wide is the shelf  ")
    first = _continue(alana, talk)
    assert first.status_code == 200
    chat = ChatSummary.model_validate(first.json())
    assert (chat.title, chat.bench_id) == ("how wide is the shelf", None)
    assert _chat_of(db_url, talk) == chat.id
    assert ChatSummary.model_validate(_continue(alana, talk).json()) == chat
    assert _chats(db_url) == 1


def test_two_asking_at_once_make_one_chat(signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    talk = _said(alana, wired, "shelf")
    with ThreadPoolExecutor(4) as pool:
        asked = [pool.submit(_continue, alana, talk) for _ in range(4)]
        got = [a.result() for a in asked]
    assert [r.status_code for r in got] == [200] * 4
    assert len({r.json()["id"] for r in got}) == 1 and _chats(db_url) == 1


def test_another_persons_a_missing_an_evals_and_a_deleted_chats_are_the_same_404(
        signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    talk = _said(alana, wired, "shelf")
    _refused(_continue(signed_in(SAM), talk))
    assert _chats(db_url) == 0
    alana = signed_in(ALANA)
    _refused(_continue(alana, talk + 1000))
    scalar(db_url, "UPDATE conversations SET eval = true, remembered = false WHERE id = %s RETURNING id", (talk,))
    _refused(_continue(alana, talk))
    assert _chats(db_url) == 0
    scalar(db_url, "UPDATE conversations SET eval = false WHERE id = %s RETURNING id", (talk,))
    chat = _continue(alana, talk).json()["id"]
    assert alana.delete(f"/api/chats/{chat}").status_code == 204
    _refused(_continue(alana, talk))


def test_a_conversation_in_another_participants_chat_is_the_same_404_and_stays_on_the_stream(
        signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    talk = _said(alana, wired, "shelf")
    scalar(db_url, "INSERT INTO conversation_participants (conversation_id, household_id, person_id) "
                   "VALUES (%s, %s, %s) RETURNING person_id", (talk, SAM.household_id, SAM.id))
    assert _continue(signed_in(SAM), talk).status_code == 200
    alana = signed_in(ALANA)
    scalar(db_url, "INSERT INTO conversation_threads (thread, household_id, conversation_id) VALUES ('other', %s, %s) "
                   "RETURNING conversation_id", (ALANA.household_id, talk))
    _refused(_continue(alana, talk))
    assert scalar(db_url, "SELECT count(*) FROM conversation_threads WHERE thread = 'other'") == 1


def test_what_is_said_next_in_the_chat_and_to_the_stream_each_lands_there_and_both_hear_the_exchange(
        signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    talk = _said(alana, wired, "the shelf is 24 centimetres")
    chat = _continue(alana, talk).json()["id"]
    in_chat = _said(alana, wired, "and how deep", f"/api/chats/{chat}/messages")
    assert in_chat != talk and _chat_of(db_url, in_chat) == chat
    assert "24 centimetres" in _heard(wired.inference.prompts[-1])
    later = _said(alana, wired, "lights off")
    assert later not in (talk, in_chat) and _chat_of(db_url, later) is None
    assert "24 centimetres" in _heard(wired.inference.prompts[-1])
    assert scalar(db_url, "SELECT count(*) FROM turns WHERE conversation_id = %s", (talk,)) == 2
    assert alana.get("/api/chat/conversation").json()["conversation_id"] == later


def test_continuing_a_chats_own_conversation_answers_that_chat_and_leaves_its_thread(
        signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    chat = alana.post("/api/chats", json={"title": "Shed"}).json()["id"]
    talk = _said(alana, wired, "screws", f"/api/chats/{chat}/messages")
    assert _continue(alana, talk).json()["id"] == chat
    assert _said(alana, wired, "nails", f"/api/chats/{chat}/messages") == talk


def test_the_reads_say_whether_a_conversation_is_a_chat_or_can_become_one(
        signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    talk = _said(alana, wired, "shelf")

    def standing() -> list[tuple[int | None, bool]]:
        got = alana.get(f"/api/chat/conversations/{talk}").json()
        return [(got["chat_id"], got["continuable"])]

    open_now = alana.get("/api/chat/conversation").json()
    assert (open_now["chat_id"], open_now["continuable"]) == (None, True)
    assert standing() == [(None, True)]
    chat = _continue(alana, talk).json()["id"]
    assert standing() == [(chat, False)]
    assert alana.delete(f"/api/chats/{chat}").status_code == 204
    assert standing() == [(None, False)]
