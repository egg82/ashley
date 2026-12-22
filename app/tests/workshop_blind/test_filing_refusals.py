"""Every documented refusal of `POST /api/chats/{id}/file` and `/project`, each leaving every row of the database as
it was, and a filing that breaks part way or runs twice at once."""

from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor

import psycopg
import pytest
from ashley.people.model import Person
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from fastapi.testclient import TestClient
from filing_support import (add, answer, box as box, chat_of, detail, do, everything, execute, file,
                            furnished_project, loose_with, make, new_chat, picture)
from httpx2 import Response
from respond_support import ALANA, SAM, Fakes, wired as wired
from test_chat_own_pieces import Box
from test_workshop_routes import opened, unwired_as

ZED = Person(3, 20, "Zed")
MISSING = 999_999
NOT_FOUND = (404, "not_found", None)


def loaded(client: TestClient, db_url: str, *titles: str) -> tuple[int, int]:
    """A loose chat with linked and saved pieces on its own bench."""
    chat, bench = loose_with(client, db_url, *titles)
    ids = [p.id for p in detail(client, bench).pieces]
    do(client, bench, type="link", from_id=ids[0], kind="part_of", to_id=ids[1])
    do(client, bench, type="save", piece_id=ids[0])
    return chat, bench


def refused(db_url: str, call: Callable[[], Response], expected: tuple[int, str, str | None]) -> None:
    before = everything(db_url)
    response = call()
    assert answer(response) == expected, response.text
    assert everything(db_url) == before


@pytest.mark.parametrize("room", [0, 1, 2])
def test_a_project_without_room_for_every_piece_takes_none_of_them(box: Box, db_url: str, room: int) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    for n in range(50 - 3 - room):
        add(client, project, f"filler {n}")
    chat, _own = loaded(client, db_url, "c-one", "c-two", "c-three")

    refused(db_url, lambda: file(client, chat, project), (409, "refused", "full"))


@pytest.mark.parametrize("how", ["started there", "filed", "made"])
def test_a_chat_already_in_a_project_is_neither_filed_nor_made_one(box: Box, db_url: str, how: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    other = opened(client, "other").id
    if how == "started there":
        chat = new_chat(client, project=project)
    else:
        chat, _own = loaded(client, db_url, "c-one", "c-two")
        assert (file(client, chat, project) if how == "filed" else make(client, chat)).status_code == 200

    in_project = (409, "in_project", None)
    refused(db_url, lambda: file(client, chat, other), in_project)
    refused(db_url, lambda: file(client, chat, project), in_project)
    refused(db_url, lambda: make(client, chat, "Again"), in_project)


def test_a_closed_project_a_missing_one_and_a_bench_that_is_no_project_are_not_found(box: Box, db_url: str) -> None:
    client = box(ALANA)
    closed, _ = furnished_project(client, db_url)
    assert client.post(f"/api/benches/{closed}/close").status_code == 200
    chat, own = loaded(client, db_url, "c-one", "c-two")
    _other, unlisted = loaded(client, db_url, "d-one", "d-two")
    for target in (closed, MISSING, unlisted, own):
        refused(db_url, lambda: file(client, chat, target), NOT_FOUND)
    bare = new_chat(client)
    for target in (closed, MISSING, unlisted):
        refused(db_url, lambda: file(client, bare, target), NOT_FOUND)


def test_someone_elses_chat_or_project_is_not_found(box: Box, db_url: str) -> None:
    execute(db_url, "INSERT INTO households (id, name) OVERRIDING SYSTEM VALUE VALUES (20, 'away')",
            "INSERT INTO people (id, household_id, name) OVERRIDING SYSTEM VALUE VALUES (3, 20, 'z')")
    mine, _ = furnished_project(box(ALANA), db_url)
    chat, _own = loaded(box(ALANA), db_url, "c-one", "c-two")
    bare = new_chat(box(ALANA))
    for who in (SAM, ZED):
        theirs = opened(box(who), f"of {who.name}").id
        for target in (chat, bare):
            refused(db_url, lambda: file(box(who), target, theirs), NOT_FOUND)
            refused(db_url, lambda: file(box(who), target, mine), NOT_FOUND)
            refused(db_url, lambda: make(box(who), target), NOT_FOUND)
            refused(db_url, lambda: file(box(ALANA), target, theirs), NOT_FOUND)


def test_a_deleted_chat_and_a_missing_one_are_not_found(box: Box, db_url: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat, _own = loaded(client, db_url, "c-one", "c-two")
    bare = new_chat(client)
    for gone in (chat, bare):
        assert client.delete(f"/api/chats/{gone}").status_code == 204
    for target in (chat, bare, MISSING):
        refused(db_url, lambda: file(client, target, project), NOT_FOUND)
        refused(db_url, lambda: make(client, target), NOT_FOUND)


@pytest.mark.parametrize("own_bench", [True, False])
def test_a_title_of_only_whitespace_is_refused(box: Box, db_url: str, own_bench: bool) -> None:
    client = box(ALANA)
    chat = loaded(client, db_url, "c-one", "c-two")[0] if own_bench else new_chat(client)

    for title in ("", "   \n\t "):
        refused(db_url, lambda: make(client, chat, title), (422, "refused", None))


def test_a_malformed_body_is_422(box: Box, db_url: str) -> None:
    client = box(ALANA)
    chat = new_chat(client)
    before = everything(db_url)
    for path, body in (("file", {}), ("file", {"project": 0}), ("file", {"project": "shed"}),
                       ("project", {}), ("project", {"title": None})):
        assert client.post(f"/api/chats/{chat}/{path}", json=body).status_code == 422, (path, body)
    assert everything(db_url) == before


def test_another_sites_request_is_forbidden_and_a_signed_out_one_unauthorized(box: Box, db_url: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat, _own = loaded(client, db_url, "c-one", "c-two")
    calls = ((f"/api/chats/{chat}/file", {"project": project}), (f"/api/chats/{chat}/project", {"title": "Shed"}))
    before = everything(db_url)
    box.app.dependency_overrides.clear()  # the site check is the sign-in's, so it must not be stood in for
    for path, body in calls:
        forbidden = client.post(path, json=body, headers={"origin": "https://elsewhere.test"})
        assert (forbidden.status_code, forbidden.json()["code"]) == (403, "forbidden")
        signed_out = client.post(path, json=body)
        assert (signed_out.status_code, signed_out.json()["code"]) == (401, "unauthorized")
    assert everything(db_url) == before


def test_without_a_database_both_are_unavailable(wired: Fakes) -> None:
    client = unwired_as(ALANA, wired)
    for response in (file(client, 1, 1), make(client, 1)):
        assert (response.status_code, response.json()["code"]) == (503, "unavailable")


@pytest.mark.parametrize("write", ["INSERT ON bench_commands", "INSERT ON bench_links", "INSERT ON bench_saves",
                                   "UPDATE ON chats", "UPDATE ON benches"])
def test_a_filing_that_loses_the_database_at_any_write_changes_nothing(box: Box, db_url: str, write: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat, _own = loaded(client, db_url, "c-one", "c-two")
    execute(db_url, "CREATE FUNCTION planted() RETURNS trigger LANGUAGE plpgsql AS "
                    "$$ BEGIN RAISE EXCEPTION 'planted' USING ERRCODE = 'admin_shutdown'; END $$",
            f"CREATE TRIGGER planted BEFORE {write} FOR EACH ROW EXECUTE FUNCTION planted()")

    refused(db_url, lambda: file(client, chat, project), (503, "unavailable", None))


def at_once(db_url: str, *calls: Callable[[], Response]) -> list[Response]:
    """Every call in flight together: `benches` is locked against writers until each is waiting on a lock, so all have
    read the chat as it was before any of them wrote."""
    waiting = ("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
               "AND wait_event_type = 'Lock'")
    with ThreadPoolExecutor(len(calls)) as pool, psycopg.connect(db_url) as holder, \
            psycopg.connect(db_url, autocommit=True) as watcher:
        holder.execute("LOCK TABLE benches IN EXCLUSIVE MODE")
        running: list[Future[Response]] = [pool.submit(call) for call in calls]
        held = 0
        for _ in range(400):
            row = watcher.execute(waiting.encode()).fetchone()
            assert row is not None
            held = int(row[0])
            if held >= len(calls) or any(r.done() for r in running):
                break
            watcher.execute("SELECT pg_sleep(0.01)")
        if held != len(calls):  # not an AssertionError: a harness that missed the race must not count as the defect
            raise RuntimeError(f"{held} of {len(calls)} calls were waiting together")
        holder.commit()
        return [r.result(timeout=20) for r in running]


RACE = ("a filing reads that the chat is loose before the transaction that moves it, and nothing checks again: both "
        "calls are 200 and the pieces are copied twice (unforced double requests did so 8 times in 8)")


def one_won(responses: list[Response], loser: tuple[int, str, str | None]) -> int:
    """Which of two calls won, the other refused as `loser`."""
    statuses = [r.status_code for r in responses]
    assert sorted(statuses) == [200, loser[0]], [r.text for r in responses]
    winner = statuses.index(200)
    assert answer(responses[1 - winner]) == loser
    return winner


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=RACE)
@pytest.mark.parametrize("same", [True, False])
def test_filing_a_chat_twice_at_once_carries_it_once(box: Box, db_url: str, same: bool) -> None:
    client = box(ALANA)
    first, _ = furnished_project(client, db_url)
    second = first if same else opened(client, "other").id
    chat, _own = loaded(client, db_url, "c-one", "c-two")
    had = len(detail(client, first).pieces) + (0 if same else len(detail(client, second).pieces))

    got = at_once(db_url, lambda: file(client, chat, first), lambda: file(client, chat, second))

    won = (first, second)[one_won(got, (409, "in_project", None))]
    assert chat_of(client, chat).bench_id == won
    layout = [p.title for bench in {first, second} for p in detail(client, bench).pieces]
    assert sorted(t for t in layout if t.startswith("c-")) == ["c-one", "c-two"] and len(layout) == had + 2
    assert picture(client, won)["saved"].count("c-one") == 1


def test_two_chats_racing_for_the_last_room_leave_one_of_them_as_it_was(box: Box, db_url: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    for n in range(45):
        add(client, project, f"filler {n}")
    chats = [loaded(client, db_url, f"{x}-one", f"{x}-two") for x in "cd"]
    before = [detail(client, own) for _, own in chats]

    got = at_once(db_url, *[lambda c=chat: file(client, c, project) for chat, _ in chats])

    lost = 1 - one_won(got, (409, "refused", "full"))
    assert detail(client, project).bench.piece_count == 50
    assert chat_of(client, chats[lost][0]).bench_id == chats[lost][1]
    assert detail(client, chats[lost][1]) == before[lost]


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="both are 200: the chat is filed, and its closed bench is also listed as a project")
def test_filing_and_making_a_project_at_once_leaves_the_chat_in_one_project(box: Box, db_url: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat, own = loaded(client, db_url, "c-one", "c-two")

    got = at_once(db_url, lambda: file(client, chat, project), lambda: make(client, chat))

    filed = one_won(got, (409, "in_project", None)) == 0
    assert chat_of(client, chat).bench_id == (project if filed else own)
    mine, theirs = detail(client, own).bench, picture(client, project)["layout"]
    assert (mine.bench_listed, mine.closed_at is None) == (not filed, not filed)
    assert ("c-one" in theirs) == filed


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="both make a listed bench for a chat that had none, and one of them is left with no chat")
def test_making_a_new_project_of_a_chat_twice_at_once_makes_one(box: Box, db_url: str) -> None:
    client = box(ALANA)
    chat = new_chat(client)

    got = at_once(db_url, lambda: make(client, chat, "one"), lambda: make(client, chat, "two"))

    one_won(got, (409, "in_project", None))
    made = everything(db_url)["benches"]
    assert len(made) == 1, made


def test_a_chat_whose_filing_was_refused_goes_on_working_on_its_own_bench(box: Box, db_url: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    for n in range(47):
        add(client, project, f"filler {n}")
    chat, own = loaded(client, db_url, "c-one", "c-two")

    refused(db_url, lambda: file(client, chat, project), (409, "refused", "full"))
    add(client, own, "c-still-works")
    assert chat_of(client, chat).bench_id == own
