"""A loose chat joining a project, through the real app over a real database with the model scripted: filing replays the
chat's own bench onto the project's, all or nothing, keeping each piece's body, the message it draws under, its links
and saved state; making a chat a project lists its own bench with nothing copied; a new chat can start in a project."""

import json
from collections.abc import Generator
from typing import Any

import pytest
from ashley import services
from ashley.files.memory import MemoryStore
from ashley.files.store import ObjectStore
from ashley.api.chats_models import ChatSummary
from ashley.conversations.inflight import InFlight
from ashley.inference.inference import Inference
from ashley.inference.model import ToolCall, ToolCalls
from ashley.inference.reply import Reply
from ashley.main import create_app
from ashley.people.people import People
from ashley.settings import Settings
from ashley.workshop import bench_file, rules as bench_rules
from ashley.workshop.model import HER, Owner
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar
from fastapi.testclient import TestClient
from respond_support import ALANA, HOME, SAM, Fakes, wired as wired
from test_workshop_routes import PUBLIC, As, seeded

OK = Reply(spoken="Done.", text="Done.")
Json = dict[str, Any]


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


def _adds(title: str) -> ToolCalls:
    return ToolCalls((ToolCall(f"add-{title}", "bench_add", {"kind": "note", "title": title, "body": f"{title} body"}),))


def _chat(client: TestClient, **body: Any) -> ChatSummary:
    response = client.post("/api/chats", json={"title": "Shed plans", **body})
    assert response.status_code == 201, response.text
    return ChatSummary.model_validate(response.json())


def _bench(client: TestClient, title: str) -> int:
    response = client.post("/api/benches", json={"title": title})
    assert response.status_code == 200
    return int(response.json()["id"])


def _do(client: TestClient, bench: int, command: Json) -> int:
    response = client.post(f"/api/benches/{bench}/commands", json=command)
    assert response.status_code == 200, response.text
    return int(response.json()["piece_id"])


def _read(client: TestClient, bench: int) -> Json:
    response = client.get(f"/api/benches/{bench}")
    assert response.status_code == 200
    return response.json()


def _worked(client: TestClient, wired: Fakes) -> tuple[ChatSummary, int]:
    """A loose chat whose own bench has her two pieces, each made in its own turn, a link between them, and a piece of
    the person's saved and then shelved."""
    chat = _chat(client)
    wired.inference.script = [_adds("parts"), OK, _adds("cuts"), OK]
    for text in ("list the parts", "and the cuts"):
        assert client.post(f"/api/chats/{chat.id}/messages", json={"text": text}).status_code == 200
    bench = client.get(f"/api/chats/{chat.id}").json()["bench_id"]
    parts, cuts = (p["id"] for p in _read(client, bench)["pieces"])
    _do(client, bench, {"type": "link", "from_id": cuts, "kind": "depends_on", "to_id": parts})
    spare = _do(client, bench, {"type": "add", "kind": "note", "title": "spare", "body": "spare body"})
    _do(client, bench, {"type": "save", "piece_id": spare})
    _do(client, bench, {"type": "archive", "piece_id": spare})
    return chat, bench


def _drawn(client: TestClient, chat: int) -> dict[int, list[str]]:
    """Each turn of the chat that draws pieces, by turn id, with the titles of the pieces it draws."""
    talks = client.get(f"/api/chats/{chat}/conversations").json()["talks"]
    bench = client.get(f"/api/chats/{chat}").json()["bench_id"]
    detail = _read(client, bench)
    titles = {p["id"]: p["title"] for p in [*detail["pieces"], *detail["shelf"]]}
    return {t["id"]: sorted(titles[i] for i in t["piece_ids"]) for c in talks for t in c["turns"] if t.get("piece_ids")}


def _shape(detail: Json) -> tuple[Any, ...]:
    titles = {p["id"]: p["title"] for p in [*detail["pieces"], *detail["shelf"]]}
    return ([(p["kind"], p["title"], p["body"]) for p in detail["pieces"]],
            [(p["title"], p["body"]) for p in detail["shelf"]],
            sorted((titles[l["from_id"]], l["kind"], titles[l["to_id"]]) for l in detail["links"]),
            sorted(titles[s["piece_id"]] for s in detail["saved"]))


def test_filing_carries_bodies_turns_links_and_saves_onto_the_project(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    chat, own = _worked(alana, wired)
    before, drawn = _shape(_read(alana, own)), _drawn(alana, chat.id)
    assert len(drawn) == 2 and before[2] and before[3] == ["spare"]
    project = _bench(alana, "Garden shed")
    response = alana.post(f"/api/chats/{chat.id}/file", json={"project": project})
    assert response.status_code == 200, response.text
    assert response.json()["bench_id"] == project
    assert _shape(_read(alana, project)) == before
    assert _drawn(alana, chat.id) == drawn
    left = _read(alana, own)
    assert left["bench"]["closed_at"] is not None and _shape(left) == before
    [listed] = alana.get("/api/benches").json()["benches"]
    assert (listed["id"], listed["chat_count"], listed["piece_count"]) == (project, 1, 2)


def test_filing_into_a_project_with_no_room_changes_nothing(signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    chat, own = _worked(alana, wired)
    project = _bench(alana, "Full shed")
    for n in range(49):
        _do(alana, project, {"type": "add", "kind": "note", "title": f"n{n}", "body": "x"})
    logged = "SELECT count(*) FROM bench_commands WHERE bench_id = %s"
    was = (_read(alana, own), _read(alana, project), alana.get(f"/api/chats/{chat.id}").json(),
           scalar(db_url, logged, (own,)), scalar(db_url, logged, (project,)))
    response = alana.post(f"/api/chats/{chat.id}/file", json={"project": project})
    assert response.status_code == 409
    assert (response.json()["code"], response.json()["reason"]) == ("refused", "full")
    assert (_read(alana, own), _read(alana, project), alana.get(f"/api/chats/{chat.id}").json(),
            scalar(db_url, logged, (own,)), scalar(db_url, logged, (project,))) == was


def test_filing_twice_is_refused_as_in_a_project(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    chat, _ = _worked(alana, wired)
    first, second = _bench(alana, "Shed"), _bench(alana, "Porch")
    assert alana.post(f"/api/chats/{chat.id}/file", json={"project": first}).status_code == 200
    again = alana.post(f"/api/chats/{chat.id}/file", json={"project": second})
    assert again.status_code == 409 and again.json()["code"] == "in_project"
    assert alana.get(f"/api/chats/{chat.id}").json()["bench_id"] == first


def test_saved_lists_a_filed_piece_once_and_still_lists_closed_benches(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    chat, own = _worked(alana, wired)
    closed, _ = _worked(alana, wired)   # a loose chat whose own bench the person closes
    kept = alana.get(f"/api/chats/{closed.id}").json()["bench_id"]
    assert alana.post(f"/api/benches/{kept}/close").status_code == 200
    project = _bench(alana, "Shed")

    def listed() -> list[int]:
        return sorted(s["bench_id"] for s in alana.get("/api/saved").json()["saved"])

    assert listed() == sorted([own, kept])
    assert alana.post(f"/api/chats/{chat.id}/file", json={"project": project}).status_code == 200
    assert listed() == sorted([project, kept])
    assert alana.post(f"/api/benches/{project}/close").status_code == 200
    assert listed() == sorted([project, kept])


def test_a_chat_with_no_bench_is_filed_by_taking_the_project_as_its_bench(signed_in: As) -> None:
    alana = signed_in(ALANA)
    chat, project = _chat(alana), _bench(alana, "Shed")
    response = alana.post(f"/api/chats/{chat.id}/file", json={"project": project})
    assert response.status_code == 200 and response.json()["bench_id"] == project


def test_another_persons_chat_or_project_is_not_found(signed_in: As, wired: Fakes) -> None:
    sams_project = _bench(signed_in(SAM), "Sam's")
    alana = signed_in(ALANA)
    chat, _ = _worked(alana, wired)
    mine = _bench(alana, "Mine")
    assert alana.post(f"/api/chats/{chat.id}/file", json={"project": sams_project}).status_code == 404
    assert alana.post("/api/chats", json={"project": sams_project}).status_code == 404
    sam = signed_in(SAM)
    assert sam.post(f"/api/chats/{chat.id}/file", json={"project": sams_project}).status_code == 404
    assert sam.post(f"/api/chats/{chat.id}/project", json={"title": "Taken"}).status_code == 404
    assert signed_in(ALANA).get(f"/api/chats/{chat.id}").json()["bench_id"] != mine


def test_a_closed_project_is_not_found(signed_in: As) -> None:
    alana = signed_in(ALANA)
    chat, project = _chat(alana), _bench(alana, "Shed")
    assert alana.post(f"/api/benches/{project}/close").status_code == 200
    assert alana.post(f"/api/chats/{chat.id}/file", json={"project": project}).status_code == 404
    assert alana.post("/api/chats", json={"project": project}).status_code == 404


def test_making_a_chat_a_project_lists_its_own_bench_with_nothing_copied(signed_in: As, wired: Fakes,
                                                                        db_url: str) -> None:
    alana = signed_in(ALANA)
    chat, own = _worked(alana, wired)
    assert _read(alana, own)["bench"]["bench_listed"] is False
    before = _shape(_read(alana, own))
    response = alana.post(f"/api/chats/{chat.id}/project", json={"title": "  Garden shed  "})
    assert response.status_code == 200 and response.json()["bench_id"] == own
    [listed] = alana.get("/api/benches").json()["benches"]
    assert (listed["id"], listed["title"], listed["chat_count"]) == (own, "Garden shed", 1)
    assert listed["bench_listed"] is True and _read(alana, own)["bench"]["bench_listed"] is True
    assert _shape(_read(alana, own)) == before
    assert scalar(db_url, "SELECT count(*) FROM benches") == 1
    again = alana.post(f"/api/chats/{chat.id}/project", json={"title": "Again"})
    assert again.status_code == 409 and again.json()["code"] == "in_project"


def test_making_a_chat_with_no_bench_a_project_opens_a_listed_one(signed_in: As) -> None:
    alana = signed_in(ALANA)
    chat = _chat(alana)
    response = alana.post(f"/api/chats/{chat.id}/project", json={"title": "Porch"})
    assert response.status_code == 200
    [listed] = alana.get("/api/benches").json()["benches"]
    assert (listed["id"], listed["title"]) == (response.json()["bench_id"], "Porch")


def test_a_new_chat_in_a_project_lands_on_its_bench(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    project = _bench(alana, "Shed")
    chat = _chat(alana, project=project)
    assert chat.bench_id == project
    wired.inference.script = [_adds("hinges"), OK]
    assert alana.post(f"/api/chats/{chat.id}/messages", json={"text": "hinges?"}).status_code == 200
    assert [p["title"] for p in _read(alana, project)["pieces"]] == ["hinges"]


def _her(client: TestClient, wired: Fakes, chat: int, kind: str, title: str, body: str) -> None:
    call = ToolCall(f"add-{title}", "bench_add", {"kind": kind, "title": title, "body": body})
    wired.inference.script = [ToolCalls((call,)), OK]
    assert client.post(f"/api/chats/{chat}/messages", json={"text": f"add {title}"}).status_code == 200


def _cited(client: TestClient, wired: Fakes) -> tuple[int, int, int]:
    """A chat whose bench holds a note, a site of the person's and, made after, a facts piece of hers citing the site; the chat's id,
    its bench's id and the site's id."""
    chat = _chat(client)
    _her(client, wired, chat.id, "note", "filler", "filler body")
    bench = client.get(f"/api/chats/{chat.id}").json()["bench_id"]
    site = _do(client, bench, {"type": "add", "kind": "site", "title": "datasheet", "body": "https://example.com/strap"})
    row = {"kind": "choice", "name": "form", "label": "The lanyard", "value": "flat strap", "source": "datasheet",
           "piece": site}
    _her(client, wired, chat.id, "facts", "lanyard", json.dumps({"items": [row]}))
    return chat.id, bench, site


def _cites(client: TestClient, bench: int) -> tuple[int, str]:
    """The piece the facts piece on `bench` cites, and the title of the piece that has that id."""
    detail = _read(client, bench)
    titles = {p["id"]: p["title"] for p in detail["pieces"]}
    [facts] = (p for p in detail["pieces"] if p["kind"] == "facts")
    cited = int(json.loads(facts["body"])["items"][0]["piece"])
    return cited, titles[cited]


def test_filing_a_facts_piece_makes_its_citation_name_the_cited_piece_on_the_project(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    chat, own, site = _cited(alana, wired)
    assert _cites(alana, own) == (site, "datasheet")
    project = _bench(alana, "Garden shed")
    for n in range(3):
        _do(alana, project, {"type": "add", "kind": "note", "title": f"n{n}", "body": "x"})
    response = alana.post(f"/api/chats/{chat}/file", json={"project": project})
    assert response.status_code == 200, response.text
    cited, title = _cites(alana, project)
    assert title == "datasheet" and cited != site


def test_filing_a_facts_piece_whose_cited_piece_is_not_on_the_bench_is_refused(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    chat, own, site = _cited(alana, wired)
    _do(alana, own, {"type": "remove", "piece_id": site})
    project = _bench(alana, "Garden shed")
    response = alana.post(f"/api/chats/{chat}/file", json={"project": project})
    assert response.status_code == 409
    assert (response.json()["code"], response.json()["reason"]) == ("refused", "bad_citation")
    assert _read(alana, project)["pieces"] == []


def test_filing_a_capture_makes_it_name_its_file_on_the_project(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    chat = _chat(alana)
    _her(alana, wired, chat.id, "note", "filler", "filler body")
    own = alana.get(f"/api/chats/{chat.id}").json()["bench_id"]
    services.register(ObjectStore, MemoryStore())
    trace = b"$timescale 1 ns $end $var wire 1 ! D0 $end $enddefinitions $end #0 0! #5 1!"
    assert alana.portal is not None
    _, sent = alana.portal.call(bench_file.add_file, Owner(HOME.id, ALANA.id), own, HER, trace, "t.vcd", "text/plain",
                                bench_rules.load())
    file = sent.piece_id
    _do(alana, own, {"type": "add", "kind": "capture", "title": "trace", "body": json.dumps({"file": file})})
    project = _bench(alana, "Garden shed")
    for n in range(3):
        _do(alana, project, {"type": "add", "kind": "note", "title": f"n{n}", "body": "x"})
    response = alana.post(f"/api/chats/{chat.id}/file", json={"project": project})
    assert response.status_code == 200, response.text
    pieces = {p["id"]: p for p in _read(alana, project)["pieces"]}
    [capture] = (p for p in pieces.values() if p["kind"] == "capture")
    named = json.loads(capture["body"])["file"]
    assert named != file and pieces[named]["title"] == "t.vcd"
