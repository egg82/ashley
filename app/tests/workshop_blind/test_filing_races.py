"""Two requests that would each give a chat its bench or its project, in flight together and in a set order: two filings
of a chat with no bench, and a filing or a making while her turn gives the chat its first bench. Written with the fix,
not blind."""

from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor

import psycopg
import pytest
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from fastapi.testclient import TestClient
from filing_support import (answer, box as box, chat_of, detail, everything, file, furnished_project, make,
                            new_chat, picture)
from httpx2 import Response
from respond_support import ALANA, Fakes, wired as wired
from test_chat_own_pieces import Box
from test_workshop_routes import opened

from ashley.inference.model import ToolCall, ToolCalls
from ashley.inference.reply import Reply

IN_PROJECT = (409, "in_project", None)


def in_order(db_url: str, *calls: Callable[[], Response], bench: int | None = None) -> list[Response]:
    """Every call in flight together, each started once those before it are waiting on a lock: `benches` is locked
    against writers until all are, or with `bench` that one's row, whose waiters take it in the order they came."""
    waiting = ("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
               "AND wait_event_type = 'Lock'")
    with ThreadPoolExecutor(len(calls)) as pool, psycopg.connect(db_url) as holder, \
            psycopg.connect(db_url, autocommit=True) as watcher:
        if bench is None:
            holder.execute("LOCK TABLE benches IN EXCLUSIVE MODE")
        else:
            holder.execute("SELECT 1 FROM benches WHERE id = %s FOR UPDATE", (bench,))
        running: list[Future[Response]] = []
        for call in calls:
            running.append(pool.submit(call))
            held = 0
            for _ in range(1000):
                row = watcher.execute(waiting.encode()).fetchone()
                assert row is not None
                held = int(row[0])
                if held >= len(running) or running[-1].done():
                    break
                watcher.execute("SELECT pg_sleep(0.01)")
            if held != len(running):  # not an AssertionError: a harness that missed the race is no verdict
                raise RuntimeError(f"{held} of {len(running)} calls were waiting together")
        holder.commit()
        return [r.result(timeout=20) for r in running]


def turn(client: TestClient, wired: Fakes, chat: int) -> Callable[[], Response]:
    """A message in the chat that she answers by adding the note `c-hers`."""
    call = ToolCall("add", "bench_add", {"kind": "note", "title": "c-hers", "body": "body of c-hers"})
    wired.inference.script = [ToolCalls((call,)), Reply(spoken="Done.", text="Done.")]
    return lambda: client.post(f"/api/chats/{chat}/messages", json={"text": "note it"})


def benches(db_url: str) -> int:
    return len(everything(db_url)["benches"])


@pytest.mark.parametrize("same", [True, False])
def test_two_filings_of_a_chat_with_no_bench_take_one(box: Box, db_url: str, same: bool) -> None:
    client = box(ALANA)
    first, _ = furnished_project(client, db_url)
    second = first if same else opened(client, "other").id
    chat = new_chat(client)

    won, lost = in_order(db_url, lambda: file(client, chat, first), lambda: file(client, chat, second))

    assert (won.status_code, answer(lost)) == (200, IN_PROJECT), (won.text, lost.text)
    assert chat_of(client, chat).bench_id == first


@pytest.mark.parametrize("request_first", [True, False])
def test_filing_while_her_turn_gives_the_chat_its_bench_leaves_it_in_the_project(
        box: Box, db_url: str, wired: Fakes, request_first: bool) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat = new_chat(client)
    filing = lambda: file(client, chat, project)
    hers = turn(client, wired, chat)

    got = in_order(db_url, *((filing, hers) if request_first else (hers, filing)))

    assert [r.status_code for r in got] == [200, 200], [r.text for r in got]
    assert chat_of(client, chat).bench_id == project
    # When she came first the filing takes her new bench, and may close it before her piece reaches it, so only the
    # order with the filing first says where the piece is.
    if request_first:
        assert "c-hers" in picture(client, project)["layout"]
    assert benches(db_url) == (1 if request_first else 2)


@pytest.mark.parametrize("request_first", [True, False])
def test_making_a_project_while_her_turn_gives_the_chat_its_bench_makes_one_bench(
        box: Box, db_url: str, wired: Fakes, request_first: bool) -> None:
    client = box(ALANA)
    chat = new_chat(client)
    making = lambda: make(client, chat, "Shed")
    hers = turn(client, wired, chat)

    got = in_order(db_url, *((making, hers) if request_first else (hers, making)))

    assert [r.status_code for r in got] == [200, 200], [r.text for r in got]
    bench = chat_of(client, chat).bench_id
    assert bench is not None and benches(db_url) == 1
    mine = detail(client, bench)
    assert (mine.bench.bench_listed, mine.bench.title) == (True, "Shed")
    assert [p.title for p in mine.pieces] == ["c-hers"]


def test_two_drops_into_a_chat_with_no_bench_make_one_bench(box: Box, db_url: str) -> None:
    client = box(ALANA)
    chat = new_chat(client)
    link = lambda: client.post(f"/api/chats/{chat}/links", json={"kind": "site", "url": "https://example.org/a"})

    got = in_order(db_url, link, link)

    assert [r.status_code for r in got] == [200, 200], [r.text for r in got]
    assert benches(db_url) == 1
