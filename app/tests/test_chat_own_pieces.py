"""A person's own changes from a chat, through the real app over a real database: a command or an upload sent with
`turn_id`, one of their turns in a conversation of their chat on the bench, is logged with it and drawn under that turn
in the chat's conversations; a turn of someone else's, or of theirs off this bench's chat, is refused and adds
nothing. A file or a link put into the chat itself brings its own turn, and the chat's bench when it has none."""

import logging
from collections.abc import Generator

import pytest
from ashley import services
from ashley.api.chats_models import ChatConversations, ChatDropped, ChatSummary
from ashley.api.person import person_signed_in, person_uploading
from ashley.api.workshop_models import BenchDetail
from ashley.conversations.model import NewTurn
from ashley.files.memory import MemoryStore
from ashley.files.store import ObjectStore
from ashley.main import create_app
from ashley.people.model import Person
from ashley.settings import Settings
from ashley.signin.model import SignedIn
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import ascalar, run, service
from contract.conversations_support import scalar as run_scalar
from fastapi import FastAPI
from fastapi.testclient import TestClient
from files_support import PNG
from respond_support import ALANA, SAM
from test_workshop_routes import ADD, PUBLIC, command, opened, seeded


class Box:
    """One app over the test database, the object store in memory, signed in as whoever `__call__` names last."""

    def __init__(self, app: FastAPI, client: TestClient) -> None:
        self.app = app
        self.client = client

    def __call__(self, who: Person) -> TestClient:
        for dependency in (person_signed_in, person_uploading):
            self.app.dependency_overrides[dependency] = lambda: SignedIn(1, who)
        return self.client


@pytest.fixture
def box(db_url: str) -> Generator[Box]:
    seeded(db_url)
    settings = Settings(database_url=db_url, build_version="test", public_url=PUBLIC, files_endpoints="http://nas.invalid",
                        files_bucket="ashley", files_access_key="k", files_secret_key="s", files_link_key="l" * 40)
    app = create_app(settings)
    with TestClient(app, base_url=PUBLIC, headers={"origin": PUBLIC}) as client:
        services.register(ObjectStore, MemoryStore())
        yield Box(app, client)
    services.unregister(Workshop)
    services.unregister(ObjectStore)


def said(db_url: str, who: Person, chat_id: int | None, thread: str) -> int:
    """A turn `who` said on `thread`, its conversation made one of chat `chat_id` when that is set."""
    made: list[int] = []

    async def scenario() -> None:
        async with service(db_url) as conv:
            found = await conv.for_thread(who.household_id, thread, "chat", [who.id])
            made.append((await conv.add_turn(found.id, NewTurn("person", "here's mine", who.id))).id)
            if chat_id is not None:
                await ascalar(db_url, "UPDATE conversations SET chat_id = %s WHERE id = %s RETURNING id",
                              (chat_id, found.id))

    run(scenario())
    return made[0]


def on_bench(client: TestClient) -> tuple[int, int]:
    bench = opened(client).id
    response = client.post("/api/chats", json={"project": bench})
    assert response.status_code == 201
    return bench, ChatSummary.model_validate(response.json()).id


def under(client: TestClient, chat_id: int) -> dict[int, list[int]]:
    got = ChatConversations.model_validate(client.get(f"/api/chats/{chat_id}/conversations").json())
    return {t.id: t.piece_ids for c in got.talks for t in c.turns}


def upload(client: TestClient, bench: int, turn: int | None = None) -> tuple[int, dict[str, object]]:
    response = client.post(f"/api/benches/{bench}/files", content=PNG, params={} if turn is None else {"turn_id": turn},
                           headers={"content-type": "application/octet-stream", "x-file-name": "plan.png"})
    return response.status_code, response.json()


def test_a_command_and_an_upload_sent_with_a_turn_draw_under_that_turn(box: Box, db_url: str) -> None:
    alana = box(ALANA)
    bench, chat = on_bench(alana)
    turn = said(db_url, ALANA, chat, f"chat:{chat}")
    added = alana.post(f"/api/benches/{bench}/commands", json=ADD, params={"turn_id": turn})
    assert added.status_code == 200 and added.json()["piece_id"] == 1
    assert upload(alana, bench, turn) == (200, {"seq": 2, "piece_id": 2})
    assert command(alana, bench, ADD)[0] == 200
    assert under(alana, chat) == {turn: [1, 2]}
    recent = BenchDetail.model_validate(alana.get(f"/api/benches/{bench}").json()).recent
    assert [(r.seq, r.author, r.by_turn) for r in recent] == [(1, "person", turn), (2, "person", turn), (3, "person", None)]


def test_a_turn_not_of_the_person_on_this_benchs_chat_is_refused_and_adds_nothing(box: Box, db_url: str) -> None:
    alana = box(ALANA)
    bench, chat = on_bench(alana)
    _, other_chat = on_bench(alana)
    sams = said(db_url, SAM, chat, f"chat:{chat}:sam")
    elsewhere = said(db_url, ALANA, other_chat, f"chat:{other_chat}")
    loose = said(db_url, ALANA, None, f"person:{ALANA.id}:web")
    for turn in (sams, elsewhere, loose, 999999):
        refused = alana.post(f"/api/benches/{bench}/commands", json=ADD, params={"turn_id": turn})
        assert (refused.status_code, refused.json()["code"]) == (422, "refused")
        assert upload(alana, bench, turn)[0] == 422
    assert BenchDetail.model_validate(alana.get(f"/api/benches/{bench}").json()).pieces == []


def drop(client: TestClient, chat: int, data: bytes = PNG) -> tuple[int, dict[str, object]]:
    response = client.post(f"/api/chats/{chat}/files", content=data,
                           headers={"content-type": "application/octet-stream", "x-file-name": "plan%20v2.png"})
    return response.status_code, response.json()


def test_a_drop_into_a_loose_chat_makes_one_unlisted_bench_and_draws_under_the_turn_that_brought_it(
        box: Box, db_url: str) -> None:
    alana = box(ALANA)
    response = alana.post("/api/chats", json={})
    chat = ChatSummary.model_validate(response.json()).id
    assert drop(alana, chat, b"")[0] == 422
    assert run_scalar(db_url, "SELECT count(*) FROM turns t JOIN conversations c ON c.id = t.conversation_id "
                              "WHERE c.chat_id = %s", (chat,)) == 0
    status, first = drop(alana, chat)
    assert status == 200
    got = ChatDropped.model_validate(first)
    second = ChatDropped.model_validate(drop(alana, chat)[1])
    assert second.bench_id == got.bench_id and second.turn_id != got.turn_id
    assert run_scalar(db_url, "SELECT count(*) FROM benches WHERE owner_id = %s AND NOT listed", (ALANA.id,)) == 1
    assert ChatSummary.model_validate(alana.get(f"/api/chats/{chat}").json()).bench_id == got.bench_id
    talks = ChatConversations.model_validate(alana.get(f"/api/chats/{chat}/conversations").json()).talks
    assert [(t.id, t.author, t.text, t.piece_ids) for c in talks for t in c.turns] == [
        (got.turn_id, "person", "plan v2.png", [got.piece_id]), (second.turn_id, "person", "plan v2.png", [second.piece_id])]


def test_a_drop_into_someone_elses_chat_is_not_found(box: Box) -> None:
    chat = ChatSummary.model_validate(box(ALANA).post("/api/chats", json={}).json()).id
    assert drop(box(SAM), chat)[0] == 404


def link(client: TestClient, chat: int, **sent: object) -> tuple[int, dict[str, object]]:
    response = client.post(f"/api/chats/{chat}/links", json=sent)
    return response.status_code, response.json()


def loose(client: TestClient) -> int:
    return ChatSummary.model_validate(client.post("/api/chats", json={}).json()).id


TURNS = "SELECT count(*) FROM turns t JOIN conversations c ON c.id = t.conversation_id WHERE c.chat_id = %s"
PAGE = "https://example.org/shed?plan=2"
CLIP = "https://youtu.be/dQw4w9WgXcQ"


def test_a_link_into_a_chat_with_no_bench_and_no_message_makes_both_and_draws_under_its_own_turn(
        box: Box, db_url: str) -> None:
    alana = box(ALANA)
    chat = loose(alana)
    first = ChatDropped.model_validate(link(alana, chat, kind="site", url=f"  {PAGE} ")[1])
    second = ChatDropped.model_validate(link(alana, chat, kind="video", url=CLIP, start=90, title=" The  roof ")[1])
    assert second.bench_id == first.bench_id and second.turn_id != first.turn_id
    assert run_scalar(db_url, "SELECT count(*) FROM benches WHERE owner_id = %s AND NOT listed", (ALANA.id,)) == 1
    talks = ChatConversations.model_validate(alana.get(f"/api/chats/{chat}/conversations").json()).talks
    assert [(t.id, t.author, t.text, t.piece_ids) for c in talks for t in c.turns] == [
        (first.turn_id, "person", "example.org", [first.piece_id]),
        (second.turn_id, "person", "The roof", [second.piece_id])]
    pieces = BenchDetail.model_validate(alana.get(f"/api/benches/{first.bench_id}").json()).pieces
    assert [(p.kind, p.title, p.body) for p in pieces] == [
        ("site", "example.org", PAGE), ("video", "The roof", f'{{"url": "{CLIP}", "start": 90}}')]
    assert pieces[1].video is not None and pieces[1].video.start == 90


def test_an_address_the_kind_does_not_take_leaves_no_turn_and_makes_no_bench(box: Box, db_url: str) -> None:
    alana = box(ALANA)
    chat = loose(alana)
    for kind, url, reason in (("site", "http://example.org/", "bad_site"), ("site", CLIP, "bad_site"),
                              ("site", "   ", "bad_site"), ("video", PAGE, "bad_video"), ("video", "", "bad_video")):
        status, got = link(alana, chat, kind=kind, url=url)
        assert (status, got["code"], got["reason"]) == (422, "refused", reason), url
    assert link(alana, chat, kind="site", url=PAGE, start=1)[0] == 422
    assert link(alana, chat, kind="video", url=CLIP, start=10**9)[1]["reason"] == "bad_video"
    assert run_scalar(db_url, TURNS, (chat,)) == 0
    assert run_scalar(db_url, "SELECT count(*) FROM benches WHERE owner_id = %s", (ALANA.id,)) == 0
    assert ChatSummary.model_validate(alana.get(f"/api/chats/{chat}").json()).bench_id is None


def test_a_link_into_someone_elses_chat_is_not_found_and_one_into_a_closed_bench_is_gone(box: Box, db_url: str) -> None:
    alana = box(ALANA)
    bench, chat = on_bench(alana)
    assert link(box(SAM), chat, kind="site", url=PAGE)[0] == 404
    assert run_scalar(db_url, TURNS, (chat,)) == 0
    alana = box(ALANA)
    assert alana.post(f"/api/benches/{bench}/close").status_code == 200
    status, got = link(alana, chat, kind="site", url=PAGE)
    assert (status, got["code"]) == (410, "closed")
    assert BenchDetail.model_validate(alana.get(f"/api/benches/{bench}").json()).pieces == []


def test_a_link_is_logged_by_ids_alone(box: Box, caplog: pytest.LogCaptureFixture) -> None:
    alana = box(ALANA)
    chat = loose(alana)
    caplog.set_level(logging.INFO, logger="ashley")
    assert link(alana, chat, kind="site", url=PAGE, title="Secret shed")[0] == 200
    assert any("chat.linked" in r.getMessage() for r in caplog.records)
    assert not [r for r in caplog.records if "shed" in f"{r.getMessage()} {r.__dict__}".lower()]
