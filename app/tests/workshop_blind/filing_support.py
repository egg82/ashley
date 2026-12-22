"""The real app over a real database for the filing and make-a-project contracts: loose chats and projects filled only
through the routes, a bench read back by its pieces' titles (filing renumbers them), and the whole database's rows."""

import json
from collections.abc import Generator
from typing import Any

import psycopg
import pytest
from ashley import services
from ashley.api.chats_models import ChatConversations, ChatDropped, ChatSummary
from ashley.api.workshop_models import BenchDetail, BenchPiece
from ashley.conversations.inflight import InFlight
from ashley.files.memory import MemoryStore
from ashley.files.store import ObjectStore
from ashley.inference.inference import Inference
from ashley.inference.model import ToolCall, ToolCalls
from ashley.inference.reply import Reply
from ashley.main import create_app
from ashley.people.model import Person
from ashley.people.people import People
from ashley.settings import Settings
from ashley.workshop.workshop import Workshop
from fastapi.testclient import TestClient
from files_support import PNG
from httpx2 import Response
from respond_support import ALANA, Fakes
from test_chat_own_pieces import Box, said
from test_workshop_routes import PUBLIC, opened, seeded

OK = Reply(spoken="Done.", text="Done.")
Json = dict[str, Any]


@pytest.fixture
def box(db_url: str, wired: Fakes) -> Generator[Box]:
    """`test_chat_own_pieces.Box` with her model scripted too; conversations, chats and the workshop are Postgres."""
    seeded(db_url)
    settings = Settings(database_url=db_url, build_version="test", public_url=PUBLIC, files_endpoints="http://nas.invalid",
                        files_bucket="ashley", files_access_key="k", files_secret_key="s", files_link_key="l" * 40)
    app = create_app(settings)
    with TestClient(app, base_url=PUBLIC, headers={"origin": PUBLIC}) as client:
        services.register(ObjectStore, MemoryStore())
        services.register(People, wired.people)
        services.register(InFlight, InFlight.null())
        services.register(Inference, wired.inference)
        yield Box(app, client)
    services.unregister(Workshop)
    services.unregister(ObjectStore)


def chat_of(client: TestClient, chat: int) -> ChatSummary:
    return ChatSummary.model_validate(client.get(f"/api/chats/{chat}").json())


def new_chat(client: TestClient, **sent: object) -> int:
    response = client.post("/api/chats", json=sent)
    assert response.status_code == 201, response.text
    return ChatSummary.model_validate(response.json()).id


def file(client: TestClient, chat: int, project: int) -> Response:
    return client.post(f"/api/chats/{chat}/file", json={"project": project})


def make(client: TestClient, chat: int, title: str = "Shed") -> Response:
    return client.post(f"/api/chats/{chat}/project", json={"title": title})


def answer(response: Response) -> tuple[int, str, str | None]:
    """A refusal's status, code and reason."""
    body = response.json()
    return response.status_code, body.get("code", ""), body.get("reason")


def detail(client: TestClient, bench: int) -> BenchDetail:
    response = client.get(f"/api/benches/{bench}")
    assert response.status_code == 200, response.text
    return BenchDetail.model_validate(response.json())


def do(client: TestClient, bench: int, turn: int | None = None, **command: object) -> int:
    """An accepted command; the piece it changed, or 0."""
    response = client.post(f"/api/benches/{bench}/commands", json=command,
                           params={} if turn is None else {"turn_id": turn})
    assert response.status_code == 200, response.text
    return int(response.json()["piece_id"] or 0)


def add(client: TestClient, bench: int, title: str, turn: int | None = None, kind: str = "note", body: str = "") -> int:
    return do(client, bench, turn, type="add", kind=kind, title=title, body=body or f"body of {title}")


def turn_in(db_url: str, chat: int, who: Person = ALANA) -> int:
    return said(db_url, who, chat, f"chat:{chat}")


def her(client: TestClient, wired: Fakes, chat: int, title: str) -> None:
    """A message in the chat that she answers by adding a note `title`."""
    call = ToolCall(f"add-{title}", "bench_add", {"kind": "note", "title": title, "body": f"body of {title}"})
    wired.inference.script = [ToolCalls((call,)), OK]
    response = client.post(f"/api/chats/{chat}/messages", json={"text": f"note {title}"})
    assert response.status_code == 200, response.text


def dropped(client: TestClient, chat: int) -> tuple[ChatDropped, ChatDropped]:
    """A site link and a file put into the chat, each under its own turn."""
    link = client.post(f"/api/chats/{chat}/links", json={"kind": "site", "url": "https://example.org/shed"})
    upload = client.post(f"/api/chats/{chat}/files", content=PNG,
                         headers={"content-type": "application/octet-stream", "x-file-name": "plan.png"})
    assert (link.status_code, upload.status_code) == (200, 200), (link.text, upload.text)
    return ChatDropped.model_validate(link.json()), ChatDropped.model_validate(upload.json())


def furnished_project(client: TestClient, db_url: str, title: str = "shed") -> tuple[int, int]:
    """A project with three linked pieces, one of them saved, and its own chat with a piece drawn under a turn. Its
    ids overlap a loose chat's own bench's, so an id carried across unchanged points at the wrong piece."""
    bench = opened(client, title).id
    chat = new_chat(client, project=bench)
    first = add(client, bench, "p-roof", turn_in(db_url, chat))
    second = add(client, bench, "p-floor")
    add(client, bench, "p-door")
    do(client, bench, type="link", from_id=first, kind="depends_on", to_id=second)
    do(client, bench, type="save", piece_id=second)
    return bench, chat


def loose_with(client: TestClient, db_url: str, *titles: str) -> tuple[int, int]:
    """A loose chat whose own bench holds a piece per title: a dropped file under its turn, then notes. No site link,
    whose framing is measured after the request and would move rows under a whole-database comparison."""
    chat = new_chat(client)
    drop = client.post(f"/api/chats/{chat}/files", content=PNG,
                       headers={"content-type": "application/octet-stream", "x-file-name": titles[0]})
    assert drop.status_code == 200, drop.text
    bench = ChatDropped.model_validate(drop.json()).bench_id
    for title in titles[1:]:
        add(client, bench, title)
    return chat, bench


def settled(pieces: list[BenchPiece]) -> list[Json]:
    """Pieces to compare across a change: a site's framing is measured after a read, so `site` may fill in between."""
    return [p.model_dump(exclude={"site"}) for p in pieces]


def titles(client: TestClient, bench: int) -> dict[int, str]:
    got = detail(client, bench)
    return {p.id: p.title for p in (*got.pieces, *got.shelf)}


def _piece(p: BenchPiece, name: dict[int, str]) -> Json:
    return {"kind": p.kind, "body": p.body, "author": p.changed_author, "version_number": p.version_number,
            "version_of": None if p.version_of is None else name.get(p.version_of, f"no piece {p.version_of}"),
            "file": None if p.file is None else (p.file.name, p.file.size_bytes),
            "site": None if p.site is None else p.site.title}


def picture(client: TestClient, bench: int) -> Json:
    """What a bench holds, every id replaced by the title of the piece it names."""
    got = detail(client, bench)
    name = titles(client, bench)
    assert len(set(name.values())) == len(name), f"titles must be unique: {name}"
    return {"layout": {p.title: _piece(p, name) for p in got.pieces},
            "shelf": {p.title: _piece(p, name) for p in got.shelf},
            "links": sorted((name[link.from_id], link.kind, name[link.to_id]) for link in got.links),
            "saved": sorted(name[s.piece_id] for s in got.saved)}


def drawn(client: TestClient, chat: int, bench: int) -> dict[int, list[str]]:
    """Each of the chat's turns that draws a piece, with the titles of those it draws from `bench`."""
    response = client.get(f"/api/chats/{chat}/conversations")
    assert response.status_code == 200, response.text
    got = ChatConversations.model_validate(response.json())
    name = titles(client, bench)
    return {t.id: sorted(name.get(i, f"no piece {i}") for i in t.piece_ids)
            for c in got.talks for t in c.turns if t.piece_ids}


def everything(db_url: str) -> dict[str, list[str]]:
    """Every row of every table, so that "nothing changed" leaves no table out."""
    with psycopg.connect(db_url, autocommit=True) as conn:
        names = [n for (n,) in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'").fetchall()]
        return {name: sorted(json.dumps(row, sort_keys=True) for (row,) in
                             conn.execute(f'SELECT to_jsonb(t) FROM "{name}" t'.encode()).fetchall())
                for name in names}


def execute(db_url: str, *statements: str) -> None:
    with psycopg.connect(db_url, autocommit=True) as conn:
        for statement in statements:
            conn.execute(statement.encode())
