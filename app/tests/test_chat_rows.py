"""A chat's `last_line` and `results` on the chat routes, through the real app over a real database: the newest turn its
page shows, and the distinct pieces the page draws under its turns."""

import logging
from typing import Any

import pytest
from ashley.api.chats_models import ChatLastLine, ChatList, ChatSummary
from ashley.conversations.quiet import QUIET
from ashley.inference.model import ToolCalls
from ashley.workshop.postgres import PostgresWorkshop
from ashley.workshop.workshop import WorkshopUnavailable
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar
from fastapi.testclient import TestClient
from psycopg import AsyncCursor
from respond_support import ALANA, SAM, Fakes, wired as wired
from test_bench_saved_chat import adds, asked, do, drawn, new_bench, new_chat
from test_chat_own_pieces import said
from test_chats_filing import OK, signed_in as signed_in
from test_workshop_routes import ADD, As


def row(client: TestClient, chat: int) -> ChatSummary:
    """The chat as its project's list shows it, checked against the read of the chat alone."""
    one = ChatSummary.model_validate(client.get(f"/api/chats/{chat}").json())
    listed = ChatList.model_validate(client.get("/api/chats").json()).chats
    assert next(c for c in listed if c.id == chat) == one
    return one


def turn(client: TestClient, wired: Fakes, chat: int, text: str, *calls: ToolCalls) -> None:
    wired.inference.script = [*calls, OK]
    assert client.post(f"/api/chats/{chat}/messages", json={"text": text}).status_code == 200


def sql(db_url: str, query: str, *params: object) -> Any:
    return scalar(db_url, query, params)


def newest_turn(db_url: str, chat: int, author: str) -> int:
    return int(sql(db_url, "SELECT max(t.id) FROM turns t JOIN conversations c ON c.id = t.conversation_id "
                           "WHERE c.chat_id = %s AND t.author = %s", chat, author))


def test_a_chat_with_no_turn_has_no_line_and_no_results(signed_in: As) -> None:
    alana = signed_in(ALANA)
    for project in (None, new_bench(alana, "Shed")):
        got = row(alana, new_chat(alana, project))
        assert (got.last_line, got.results) == (None, 0)


def test_the_last_line_is_the_newest_turn_and_says_who_said_it(signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    chat = new_chat(alana)
    turn(alana, wired, chat, "how deep is the shelf?")
    hers = row(alana, chat).last_line
    assert hers is not None and hers.said_by == "ashley" and hers.text and hers.text != "how deep is the shelf?"
    said(db_url, ALANA, chat, f"chat:{chat}:again")
    assert row(alana, chat).last_line == ChatLastLine(said_by="person", text="here's mine")


def test_a_long_line_is_cut_and_never_logged(signed_in: As, wired: Fakes, db_url: str,
                                             caplog: pytest.LogCaptureFixture) -> None:
    alana = signed_in(ALANA)
    chat = new_chat(alana)
    turn(alana, wired, chat, "long")
    sql(db_url, "UPDATE turns SET text = %s WHERE id = %s RETURNING id", "zq" * 300, newest_turn(db_url, chat, "ashley"))
    caplog.set_level(logging.DEBUG)
    line = row(alana, chat).last_line
    assert line is not None and line.text == "zq" * 100
    assert "zqzq" not in caplog.text


def test_a_turn_the_page_does_not_show_is_not_the_last_line(signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    chat = new_chat(alana)
    turn(alana, wired, chat, "first")
    shown = row(alana, chat).last_line
    turn(alana, wired, chat, "kept to herself")
    sql(db_url, "UPDATE turns SET text = %s WHERE id = %s RETURNING id", QUIET, newest_turn(db_url, chat, "ashley"))
    assert row(alana, chat).last_line == shown
    private = said(db_url, ALANA, chat, f"chat:{chat}:private")
    sql(db_url, "UPDATE turns SET owner_id = %s, visibility = 'private' WHERE id = %s RETURNING id", SAM.id, private)
    assert row(alana, chat).last_line == shown
    evaluated = said(db_url, ALANA, chat, f"chat:{chat}:eval")
    sql(db_url, "UPDATE conversations SET eval = true WHERE id = (SELECT conversation_id FROM turns WHERE id = %s) "
                "RETURNING id", evaluated)
    assert row(alana, chat).last_line == shown


def test_results_are_the_distinct_pieces_drawn_under_the_chats_own_turns(signed_in: As, wired: Fakes,
                                                                         db_url: str) -> None:
    alana = signed_in(ALANA)
    project = new_bench(alana, "Shed")
    chat, other = new_chat(alana, project), new_chat(alana, project)
    turn(alana, wired, chat, "two", ToolCalls((*adds("parts").calls, *adds("cuts").calls)))
    assert row(alana, chat).results == 2
    parts, cuts = (p["id"] for p in alana.get(f"/api/benches/{project}").json()["pieces"])
    link = {"type": "link", "from_id": cuts, "kind": "depends_on", "to_id": parts}
    again = said(db_url, ALANA, chat, f"chat:{chat}:link")
    assert alana.post(f"/api/benches/{project}/commands", json=link, params={"turn_id": again}).status_code == 200
    assert row(alana, chat).results == 2
    asked(alana, wired, other, "elsewhere")
    do(alana, project, ADD)
    assert (row(alana, chat).results, row(alana, other).results) == (2, 1)
    own = do(alana, project, ADD, said(db_url, ALANA, chat, f"chat:{chat}:own"))
    assert row(alana, chat).results == 3 == len(drawn(alana, chat))
    do(alana, project, {"type": "archive", "piece_id": own})
    assert row(alana, chat).results == 3
    do(alana, project, {"type": "archive", "piece_id": parts})
    sql(db_url, "DELETE FROM bench_pieces WHERE bench_id = %s AND piece_id = %s RETURNING piece_id", project, parts)
    assert row(alana, chat).results == 2


def test_her_pieces_of_a_turn_with_no_answer_shown_are_not_counted(signed_in: As, wired: Fakes, db_url: str) -> None:
    alana = signed_in(ALANA)
    chat = new_chat(alana, new_bench(alana, "Shed"))
    asked(alana, wired, chat, "parts")
    sql(db_url, "UPDATE turns SET answers = NULL WHERE id = %s RETURNING id", newest_turn(db_url, chat, "ashley"))
    assert drawn(alana, chat) == set()
    assert row(alana, chat).results == 0


def test_a_count_that_cannot_be_read_is_null(signed_in: As, wired: Fakes, monkeypatch: pytest.MonkeyPatch) -> None:
    alana = signed_in(ALANA)
    chat = new_chat(alana, new_bench(alana, "Shed"))
    asked(alana, wired, chat, "parts")

    async def down(*_: object) -> None:
        raise WorkshopUnavailable("down")

    monkeypatch.setattr(PostgresWorkshop, "pieces_of_turns", down)
    got = row(alana, chat)
    assert got.results is None and got.last_line is not None


def test_a_page_of_chats_costs_the_same_statements_however_long(signed_in: As, wired: Fakes,
                                                                monkeypatch: pytest.MonkeyPatch) -> None:
    alana = signed_in(ALANA)
    project = new_bench(alana, "Shed")
    ran: list[object] = []
    execute = AsyncCursor.execute

    async def counted(self: Any, query: Any, *args: Any, **kwargs: Any) -> Any:
        ran.append(query)
        return await execute(self, query, *args, **kwargs)

    def cost(chats: int) -> int:
        monkeypatch.setattr(AsyncCursor, "execute", counted)
        ran.clear()
        listed = ChatList.model_validate(alana.get(f"/api/chats?project={project}").json()).chats
        monkeypatch.setattr(AsyncCursor, "execute", execute)
        assert [c.results for c in listed] == [1] * chats
        return len(ran)

    asked(alana, wired, new_chat(alana, project), "one")
    one = cost(1)
    for title in ("two", "three", "four"):
        asked(alana, wired, new_chat(alana, project), title)
    assert cost(4) == one > 0
