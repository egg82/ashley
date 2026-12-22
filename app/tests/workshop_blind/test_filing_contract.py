"""`POST /api/chats/{id}/file`, written from its docstring, `Workshop.file` and `decisions/channels.md`: what a filed
chat takes into the project, what the project and the chat's own bench keep, and where the chat works afterwards."""

import json

import pytest
from ashley.api.chats_models import ChatConversations, ChatSummary
from ashley.api.bench_saved_models import SavedList
from ashley.api.workshop_models import BenchList
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from fastapi.testclient import TestClient
from filing_support import (add, answer, box as box, chat_of, detail, do, drawn, dropped, everything, file,
                            furnished_project, her, new_chat, picture, settled, turn_in)
from respond_support import ALANA, Fakes, wired as wired
from test_chat_own_pieces import Box


def furnished_chat(client: TestClient, db_url: str, wired: Fakes) -> tuple[int, int]:
    """A loose chat holding her note, a dropped link and file, a two-version piece, a removed one, a shelved one, two
    links and a saved piece."""
    chat = new_chat(client, title="Plans")
    her(client, wired, chat, "c-hers")
    link, upload = dropped(client, chat)
    bench = link.bench_id
    assert upload.bench_id == bench and link.piece_id is not None
    turn = turn_in(db_url, chat)
    keep = add(client, bench, "c-keep", turn)
    do(client, bench, type="remove", piece_id=add(client, bench, "c-removed", turn))
    shelved = add(client, bench, "c-shelved", turn)
    do(client, bench, type="link", from_id=keep, kind="part_of", to_id=link.piece_id)
    do(client, bench, type="link", from_id=upload.piece_id, kind="depends_on", to_id=keep)
    do(client, bench, type="save", piece_id=keep)
    do(client, bench, type="archive", piece_id=shelved)
    newer = client.post(f"/api/benches/{bench}/pieces/{keep}/versions", params={"turn_id": turn_in(db_url, chat)},
                        json={"title": "c-keep v2", "body": "M4 screws"})
    assert newer.status_code == 200, newer.text
    return chat, bench


def said(client: TestClient, chat: int) -> list[tuple[int, str, str]]:
    got = ChatConversations.model_validate(client.get(f"/api/chats/{chat}/conversations").json())
    return sorted((t.id, t.author, t.text) for c in got.talks for t in c.turns)


def test_the_project_gains_every_piece_version_link_and_save_under_the_same_turns(
        box: Box, db_url: str, wired: Fakes) -> None:
    client = box(ALANA)
    project, project_chat = furnished_project(client, db_url)
    chat, own = furnished_chat(client, db_url, wired)
    theirs, mine = picture(client, project), picture(client, own)
    own_draws, project_draws = drawn(client, chat, own), drawn(client, project_chat, project)
    turns = said(client, chat)
    pieces_before = detail(client, project).pieces
    assert set(mine["shelf"]) == {"c-shelved"} and len(mine["links"]) == 3 and mine["saved"] == ["c-keep"]
    assert mine["layout"]["c-keep v2"]["version_number"] == 2 and len(own_draws) == 5

    response = file(client, chat, project)
    assert response.status_code == 200, response.text
    filed = ChatSummary.model_validate(response.json())
    assert (filed.id, filed.bench_id, filed.title) == (chat, project, "Plans") and chat_of(client, chat) == filed

    got = picture(client, project)
    assert got["layout"] == theirs["layout"] | mine["layout"]
    assert got["shelf"] == mine["shelf"]
    assert got["links"] == sorted(theirs["links"] + mine["links"])
    assert got["saved"] == sorted(theirs["saved"] + mine["saved"])
    # Each piece stays under the message that made it. The removed one is not carried, and the message that made the
    # new version no longer draws the older one as it did on the chat's own bench.
    made = [["c-hers"], ["example.org"], ["plan.png"], ["c-keep", "c-shelved"], ["c-keep v2"]]
    assert dict(zip(own_draws, made)) == drawn(client, chat, project)
    assert said(client, chat) == turns
    after = detail(client, project)
    assert after.pieces[:len(pieces_before)] == pieces_before
    assert drawn(client, project_chat, project) == project_draws
    assert {p.piece_version for p in (*after.pieces, *after.shelf)} == {1}


def test_each_carried_piece_is_logged_as_added_by_whoever_added_it_in_the_turn_it_was_added_in(
        box: Box, db_url: str, wired: Fakes) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat, own = furnished_chat(client, db_url, wired)

    def adds(bench: int) -> dict[str, tuple[str, int | None, int | None]]:
        got = detail(client, bench)
        name = {p.id: p.title for p in (*got.pieces, *got.shelf)}
        return {name[r.piece_id]: (r.author, r.person_id, r.by_turn) for r in got.recent
                if r.type == "add" and r.piece_id in name}

    before = adds(own)
    assert before["c-hers"][:2] == ("ashley", None) and before["c-keep"][2] is not None
    assert file(client, chat, project).status_code == 200
    after = adds(project)
    # A later version is made by the versions route, not an `add`, so it is left to the drawn-turn comparison.
    assert {title: after[title] for title in before} == before


def test_the_chats_own_bench_is_closed_as_it_stood(box: Box, db_url: str, wired: Fakes) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat, own = furnished_chat(client, db_url, wired)
    before = detail(client, own)

    assert file(client, chat, project).status_code == 200

    after = detail(client, own)
    assert after.bench.closed_at is not None and before.bench.closed_at is None
    assert (after.bench.bench_listed, after.bench.chat_count) == (False, 0)
    assert settled(after.pieces) == settled(before.pieces)
    assert (after.shelf, after.links) == (before.shelf, before.links)
    # `chat_id` is read, not kept: the chat has moved to the project, so no chat on this bench draws the piece.
    assert [s.model_dump(exclude={"chat_id"}) for s in after.saved] == [
        s.model_dump(exclude={"chat_id"}) for s in before.saved]
    assert {s.chat_id for s in after.saved} == {None}
    assert detail(client, project).bench.chat_count == 2


def test_a_save_of_a_piece_since_archived_goes_with_it(box: Box, db_url: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat = new_chat(client)
    bench = dropped(client, chat)[0].bench_id
    kept = add(client, bench, "c-kept")
    do(client, bench, type="save", piece_id=kept)
    do(client, bench, type="archive", piece_id=kept)
    assert picture(client, bench)["saved"] == ["c-kept"]

    response = file(client, chat, project)

    assert response.status_code == 200, response.text
    got = picture(client, project)
    assert "c-kept" in got["shelf"] and got["saved"] == ["c-kept", "p-floor"]


def test_a_link_to_an_archived_piece_is_listed_again_when_it_is_restored_on_the_project(
        box: Box, db_url: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat = new_chat(client)
    bench = dropped(client, chat)[0].bench_id
    first, second = add(client, bench, "c-one"), add(client, bench, "c-two")
    do(client, bench, type="link", from_id=first, kind="part_of", to_id=second)
    do(client, bench, type="archive", piece_id=second)

    response = file(client, chat, project)

    assert response.status_code == 200, response.text
    shelved = {p.title: p.id for p in detail(client, project).shelf}
    do(client, project, type="restore", piece_id=shelved["c-two"])
    assert ("c-one", "part_of", "c-two") in picture(client, project)["links"]


def test_the_saves_are_listed_for_the_project(box: Box, db_url: str, wired: Fakes) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat, _own = furnished_chat(client, db_url, wired)

    assert file(client, chat, project).status_code == 200

    listed = SavedList.model_validate(client.get(f"/api/saved?bench_id={project}").json()).saved
    name = {p.id: p.title for p in detail(client, project).pieces}
    assert sorted((name[s.piece_id], name[s.newest_id], s.chat_id) for s in listed) == [
        ("c-keep", "c-keep v2", chat), ("p-floor", "p-floor", None)]


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="`decisions/channels.md` says the cited id is kept as written; the filed piece cites the new id")
@pytest.mark.parametrize("source", ["seen", "datasheet"])
def test_a_facts_piece_citing_another_piece_keeps_the_cited_id_as_written(box: Box, db_url: str, source: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat = new_chat(client)
    bench = dropped(client, chat)[0].bench_id
    cited = add(client, bench, "c-cited")
    row = {"kind": "choice", "name": "colour", "label": "Colour", "value": "red", "source": source, "piece": cited}
    body = json.dumps({"items": [row]})
    add(client, bench, "c-facts", kind="facts", body=body)

    response = file(client, chat, project)

    assert response.status_code == 200, response.text
    assert picture(client, project)["layout"]["c-facts"]["body"] == body


def test_a_chat_with_nothing_made_just_takes_the_project_as_its_bench(box: Box, db_url: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat = new_chat(client, title="Only talk")
    turn_in(db_url, chat)
    before, turns = everything(db_url), said(client, chat)

    response = file(client, chat, project)

    assert response.status_code == 200, response.text
    assert ChatSummary.model_validate(response.json()).bench_id == project
    assert said(client, chat) == turns
    after = everything(db_url)
    assert [table for table in before if before[table] != after[table]] == ["chats"]


@pytest.mark.parametrize("made_something", [True, False])
def test_the_next_turn_after_filing_works_on_the_projects_bench(
        box: Box, db_url: str, wired: Fakes, made_something: bool) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat = new_chat(client)
    own = None
    if made_something:
        her(client, wired, chat, "c-before")
        own = chat_of(client, chat).bench_id
    assert file(client, chat, project).status_code == 200
    own_before = None if own is None else detail(client, own)

    her(client, wired, chat, "c-after")
    link, upload = dropped(client, chat)

    assert (link.bench_id, upload.bench_id) == (project, project)
    layout = picture(client, project)["layout"]
    assert "c-after" in layout and len(layout) == (7 if made_something else 6)
    assert ["c-after"] in drawn(client, chat, project).values()
    assert chat_of(client, chat).bench_id == project
    if own is not None:
        assert detail(client, own) == own_before
    listed = BenchList.model_validate(client.get("/api/benches").json()).benches
    assert [b.id for b in listed] == [project]


def test_a_chat_whose_own_bench_was_closed_can_still_be_filed(box: Box, db_url: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat = new_chat(client)
    bench = dropped(client, chat)[0].bench_id
    add(client, bench, "c-late")
    assert client.post(f"/api/benches/{bench}/close").status_code == 200

    response = file(client, chat, project)

    assert response.status_code == 200, response.text
    assert "c-late" in picture(client, project)["layout"]


def test_a_chat_that_exactly_fills_the_project_is_filed(box: Box, db_url: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    for n in range(45):
        add(client, project, f"filler {n}")
    chat = new_chat(client)
    bench = dropped(client, chat)[0].bench_id
    assert len(detail(client, project).pieces) + len(detail(client, bench).pieces) == 50

    response = file(client, chat, project)

    assert response.status_code == 200, response.text
    assert detail(client, project).bench.piece_count == 50
    assert answer(file(client, chat, project)) == (409, "in_project", None)
