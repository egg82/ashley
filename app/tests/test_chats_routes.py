"""The chat routes through the real app over a real database: one smoke test per route, a title cut to the workshop's
length, and anyone else's chat, a deleted one and a missing one all the same 404."""

from collections.abc import Generator

import pytest
from ashley import services
from ashley.api.chats_models import ChatConversations, ChatList, ChatSummary
from ashley.api.models import ErrorResponse
from ashley.conversations.model import NewTurn
from ashley.main import create_app
from ashley.settings import Settings
from ashley.workshop import rules
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import ascalar, run, service
from fastapi.testclient import TestClient
from respond_support import ALANA, SAM
from test_workshop_routes import PUBLIC, As, opened, seeded


@pytest.fixture
def signed_in(db_url: str) -> Generator[As]:
    seeded(db_url)
    app = create_app(Settings(database_url=db_url, build_version="test", public_url=PUBLIC))
    with TestClient(app, base_url=PUBLIC, headers={"origin": PUBLIC}) as client:
        yield As(app, client)
    services.unregister(Workshop)


def _made(client: TestClient, title: str | None = None) -> ChatSummary:
    response = client.post("/api/chats", json={} if title is None else {"title": title})
    assert response.status_code == 201
    return ChatSummary.model_validate(response.json())


def _formed(db_url: str, chat_id: int, *texts: str) -> int:
    """A conversation of Alana's with a turn per text, in the chat."""
    made: list[int] = []

    async def scenario() -> None:
        async with service(db_url) as conv:
            found = await conv.for_thread(ALANA.household_id, f"person:{ALANA.id}:web", "chat", [ALANA.id])
            for text in texts:
                await conv.add_turn(found.id, NewTurn("person", text, ALANA.id))
            made.append(found.id)

    run(scenario())
    run(ascalar(db_url, "UPDATE conversations SET chat_id = %s WHERE id = %s RETURNING id", (chat_id, made[0])))
    return made[0]


def test_a_chat_is_made_read_renamed_listed_and_deleted(signed_in: As) -> None:
    alana = signed_in(ALANA)
    made = _made(alana, "  Shed plans ")
    assert (made.title, made.bench_id) == ("Shed plans", None)
    assert ChatSummary.model_validate(alana.get(f"/api/chats/{made.id}").json()) == made
    renamed = alana.patch(f"/api/chats/{made.id}", json={"title": "Roof"})
    assert renamed.status_code == 200 and renamed.json()["title"] == "Roof"
    listed = ChatList.model_validate(alana.get("/api/chats").json())
    assert [c.id for c in listed.chats] == [made.id] and listed.next is None
    assert alana.delete(f"/api/chats/{made.id}").status_code == 204
    assert alana.get(f"/api/chats/{made.id}").status_code == 404
    assert ChatList.model_validate(alana.get("/api/chats").json()).chats == []


def test_the_list_pages_and_filters_by_project(signed_in: As) -> None:
    alana = signed_in(ALANA)
    first, second = _made(alana, "one"), _made(alana, "two")
    page = ChatList.model_validate(alana.get("/api/chats?limit=1").json())
    assert [c.id for c in page.chats] == [second.id] and page.next is not None
    rest = ChatList.model_validate(alana.get(f"/api/chats?limit=1&before={page.next}").json())
    assert [c.id for c in rest.chats] == [first.id] and rest.next is None
    assert [c.id for c in ChatList.model_validate(alana.get("/api/chats?project=loose").json()).chats] == [second.id, first.id]
    assert ChatList.model_validate(alana.get(f"/api/chats?project={opened(alana).id}").json()).chats == []
    assert alana.get("/api/chats?before=nonsense").status_code == 422


@pytest.mark.xfail(strict=True, reason="#481: loose reads as having no bench")
def test_the_loose_list_keeps_a_chat_with_its_own_bench_until_it_is_made_a_project(signed_in: As, db_url: str) -> None:
    alana = signed_in(ALANA)
    bare, own = _made(alana, "bare"), _made(alana, "own")
    filed = alana.post("/api/chats", json={"project": opened(alana).id}).json()["id"]
    run(ascalar(db_url, "WITH made AS (INSERT INTO benches (household_id, owner_id, title, listed) "
                        "VALUES (%s, %s, 'own', false) RETURNING id) UPDATE chats SET bench_id = made.id FROM made "
                        "WHERE chats.id = %s RETURNING chats.id", (ALANA.household_id, ALANA.id, own.id)))

    def loose() -> list[int]:
        return [c.id for c in ChatList.model_validate(alana.get("/api/chats?project=loose").json()).chats]

    assert loose() == [own.id, bare.id]
    assert filed not in loose()
    assert alana.post(f"/api/chats/{own.id}/project", json={"title": "Shed"}).status_code == 200
    assert loose() == [bare.id]


def test_a_blank_title_is_the_placeholder_and_a_long_one_is_cut_to_the_workshops_length(signed_in: As) -> None:
    alana = signed_in(ALANA)
    cap = rules.load().title_max_chars
    assert _made(alana).title == "New chat" and _made(alana, "   ").title == "New chat"
    long = _made(alana, "x" * (cap + 40))
    assert long.title == "x" * cap
    assert alana.patch(f"/api/chats/{long.id}", json={"title": "y" * (cap + 5)}).json()["title"] == "y" * cap
    refused = alana.patch(f"/api/chats/{long.id}", json={"title": "  "})
    assert refused.status_code == 422 and ErrorResponse.model_validate(refused.json()).code == "refused"


def test_a_chats_conversations_come_with_their_turns(signed_in: As, db_url: str) -> None:
    alana = signed_in(ALANA)
    made = _made(alana)
    talk = _formed(db_url, made.id, "screws?", "and washers?")
    got = ChatConversations.model_validate(alana.get(f"/api/chats/{made.id}/conversations").json())
    assert [c.id for c in got.talks] == [talk] and got.next is None
    assert [t.text for t in got.talks[0].turns] == ["screws?", "and washers?"]
    assert all(t.piece_ids == [] for t in got.talks[0].turns)
    assert alana.get(f"/api/chats/{made.id}/conversations?before=nonsense").status_code == 422


def test_anyone_elses_chat_a_deleted_one_and_a_missing_one_are_the_same_404(signed_in: As) -> None:
    alana = signed_in(ALANA)
    mine, gone = _made(alana), _made(alana)
    alana.delete(f"/api/chats/{gone.id}")
    sam = signed_in(SAM)
    seen: list[tuple[int, str]] = []
    for chat_id, who in ((mine.id, sam), (gone.id, alana), (mine.id + 1000, alana)):
        for response in (who.get(f"/api/chats/{chat_id}"), who.patch(f"/api/chats/{chat_id}", json={"title": "t"}),
                         who.delete(f"/api/chats/{chat_id}"), who.get(f"/api/chats/{chat_id}/conversations")):
            seen.append((response.status_code, ErrorResponse.model_validate(response.json()).code))
    assert set(seen) == {(404, "not_found")} and len(seen) == 12
    assert signed_in(SAM).get("/api/chats").json()["chats"] == []
    assert signed_in(ALANA).get(f"/api/chats/{mine.id}").status_code == 200
