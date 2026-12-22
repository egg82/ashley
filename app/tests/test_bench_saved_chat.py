"""The chat each save names on `/api/saved` and a bench's read, through the real app over a real database: the person's own chat whose
conversations list the save's newest version, the one whose turn made it first."""

from typing import Any

from ashley.api.bench_saved_models import SavedList
from ashley.api.chats_models import ChatConversations
from ashley.api.workshop_models import BenchDetail
from ashley.inference.model import ToolCall, ToolCalls
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar
from fastapi.testclient import TestClient
from respond_support import ALANA, SAM, Fakes, wired as wired
from test_chat_own_pieces import said
from test_chats_filing import OK, signed_in as signed_in
from test_workshop_routes import ADD, As

Json = dict[str, Any]


def new_bench(client: TestClient, title: str) -> int:
    response = client.post("/api/benches", json={"title": title})
    assert response.status_code == 200
    return int(response.json()["id"])


def new_chat(client: TestClient, project: int | None = None) -> int:
    response = client.post("/api/chats", json={"title": "Shed plans", "project": project})
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


def adds(title: str) -> ToolCalls:
    return ToolCalls((ToolCall(f"add-{title}", "bench_add", {"kind": "note", "title": title, "body": f"{title} body"}),))


def chats_of(client: TestClient) -> dict[tuple[int, int], int | None]:
    """Each listed save's (bench, newest version) to the chat it names."""
    got = SavedList.model_validate(client.get("/api/saved").json())
    return {(s.bench_id, s.newest_id): s.chat_id for s in got.saved}


def drawn(client: TestClient, chat: int) -> set[int]:
    got = ChatConversations.model_validate(client.get(f"/api/chats/{chat}/conversations").json())
    return {i for c in got.talks for t in c.turns for i in t.piece_ids}


def do(client: TestClient, bench: int, body: Json, turn: int | None = None) -> int:
    response = client.post(f"/api/benches/{bench}/commands", json=body, params={} if turn is None else {"turn_id": turn})
    assert response.status_code == 200, response.text
    return int(response.json()["piece_id"])


def asked(client: TestClient, wired: Fakes, chat: int, title: str) -> int:
    """Her piece `title`, made in a turn of `chat`."""
    wired.inference.script = [adds(title), OK]
    assert client.post(f"/api/chats/{chat}/messages", json={"text": title}).status_code == 200
    bench = client.get(f"/api/chats/{chat}").json()["bench_id"]
    return next(int(p["id"]) for p in client.get(f"/api/benches/{bench}").json()["pieces"] if p["title"] == title)


def test_two_chats_on_one_project_each_keep_their_own_saves(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    project = new_bench(alana, "Shed")
    first, second = new_chat(alana, project), new_chat(alana, project)
    parts, cuts = asked(alana, wired, first, "parts"), asked(alana, wired, second, "cuts")
    for piece in (parts, cuts):
        do(alana, project, {"type": "save", "piece_id": piece})
    assert chats_of(alana) == {(project, parts): first, (project, cuts): second}
    read = BenchDetail.model_validate(alana.get(f"/api/benches/{project}").json())
    assert {s.newest_id: s.chat_id for s in read.saved} == {parts: first, cuts: second}
    assert parts in drawn(alana, first) and cuts in drawn(alana, second)


def test_the_maker_is_named_over_a_later_chat_until_it_is_deleted(signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    project = new_bench(alana, "Shed")
    first, second = new_chat(alana, project), new_chat(alana, project)
    made = do(alana, project, ADD, said(db_url, ALANA, first, f"chat:{first}"))
    do(alana, project, {"type": "save", "piece_id": made}, said(db_url, ALANA, second, f"chat:{second}"))
    assert chats_of(alana) == {(project, made): first}
    assert alana.delete(f"/api/chats/{first}").status_code == 204
    assert chats_of(alana) == {(project, made): second}
    assert alana.delete(f"/api/chats/{second}").status_code == 204
    assert chats_of(alana) == {(project, made): None}


def test_a_new_version_made_in_another_chat_names_that_chat(signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    project = new_bench(alana, "Shed")
    first, second = new_chat(alana, project), new_chat(alana, project)
    old = asked(alana, wired, first, "v1")
    do(alana, project, {"type": "save", "piece_id": old})
    new = asked(alana, wired, second, "v2")
    do(alana, project, {"type": "link", "from_id": new, "kind": "version_of", "to_id": old})
    assert chats_of(alana) == {(project, new): second}
    assert new in drawn(alana, second) and new not in drawn(alana, first)


def test_a_piece_no_chat_draws_names_none(signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    project = new_bench(alana, "Shed")
    chat = new_chat(alana, project)
    by_hand = do(alana, project, ADD)
    unanswered = asked(alana, wired, chat, "offcuts")
    for piece in (by_hand, unanswered):
        do(alana, project, {"type": "save", "piece_id": piece})
    scalar(db_url, "UPDATE turns SET answers = NULL WHERE answers IS NOT NULL RETURNING id")
    assert drawn(alana, chat) == set()
    assert chats_of(alana) == {(project, by_hand): None, (project, unanswered): None}


def test_another_persons_chat_is_never_named(signed_in: As, db_url: str) -> None:
    sam = signed_in(SAM)
    theirs = new_chat(sam)
    alana = signed_in(ALANA)
    project = new_bench(alana, "Shed")
    mine = new_chat(alana, project)
    made = do(alana, project, ADD, said(db_url, ALANA, mine, f"chat:{mine}"))
    do(alana, project, {"type": "save", "piece_id": made})
    scalar(db_url, "UPDATE chats SET bench_id = %s WHERE id = %s RETURNING id", (project, theirs))
    scalar(db_url, "UPDATE conversations SET chat_id = %s WHERE chat_id = %s RETURNING id", (theirs, mine))
    assert chats_of(alana) == {(project, made): None}


def test_a_piece_saved_after_filing_resolves_to_the_filed_chat(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    chat = new_chat(alana)
    before = asked(alana, wired, chat, "parts")
    own = alana.get(f"/api/chats/{chat}").json()["bench_id"]
    asked(alana, wired, chat, "cuts")
    do(alana, own, {"type": "save", "piece_id": before})
    project = new_bench(alana, "Shed")
    do(alana, project, ADD)
    assert alana.post(f"/api/chats/{chat}/file", json={"project": project}).status_code == 200
    copies = {p["title"]: int(p["id"]) for p in alana.get(f"/api/benches/{project}").json()["pieces"]}
    do(alana, project, {"type": "save", "piece_id": copies["cuts"]})
    assert chats_of(alana) == {(project, copies["parts"]): chat, (project, copies["cuts"]): chat, (own, before): None}
    assert {copies["parts"], copies["cuts"]} <= drawn(alana, chat)
