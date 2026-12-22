"""A chat filed while something is already working its own bench. A drop waits on the bench's row behind the filing
(`test_filing_races.in_order`); her turn has the filing made between two of its steps. Written with the fix, not blind."""

import asyncio
import json
from collections.abc import Callable
from typing import TypeVar

import pytest
from ashley import services
from ashley.api.chats_models import ChatConversations, ChatDropped
from ashley.inference.inference import Inference
from ashley.inference.model import Prompt, Task, ToolCall, ToolCalls, ToolResults
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from fastapi.testclient import TestClient
from filing_support import OK, box as box, chat_of, detail, file, furnished_project, loose_with, new_chat, settled, titles
from httpx2 import Response
from pydantic import BaseModel
from respond_support import ALANA, FakeInference, wired as wired
from test_chat_own_pieces import Box, under
from test_filing_races import in_order

COPIED = 7
"""The id `c-b`, the second piece of `loose`, takes in the project of `furnished_project`: its log holds five commands."""


def loose(client: TestClient, db_url: str) -> tuple[int, int]:
    return loose_with(client, db_url, "c-a", "c-b")


def called(name: str, call_id: str = "", **arguments: object) -> ToolCall:
    return ToolCall(call_id or name, name, arguments)


def adds(title: str, **more: object) -> ToolCall:
    return called("bench_add", f"add-{title}", kind="note", title=title, body=f"body of {title}", **more)


T = TypeVar("T", bound=BaseModel)


class Interrupted(FakeInference):
    """Her model, scripted with `rounds` and then her answer; `call` is made just before step `at` (0 the first) answers."""

    def __init__(self, call: Callable[[], Response], rounds: tuple[ToolCalls, ...], at: int = 0) -> None:
        super().__init__(script=[*rounds, OK])
        self._call = call
        self._at = at

    async def step(self, task: Task, prompt: Prompt, output: type[T], *,
                   conversation_id: int | None = None) -> T | ToolCalls:
        if len(self.prompts) == self._at:
            got = await asyncio.to_thread(self._call)
            assert got.status_code == 200, got.text
        return await super().step(task, prompt, output, conversation_id=conversation_id)

    def results(self) -> list[tuple[str, str]]:
        """Each call's id and what it came to, as her last step was shown them: `ok`, or the outcome an error names."""
        entries = [e for e in self.prompts[-1].messages if isinstance(e, ToolResults)]
        return [(r.call_id, r.content.partition(":")[0] if r.is_error else "ok") for e in entries for r in e.results]


def interrupted(client: TestClient, chat: int, call: Callable[[], Response], *rounds: ToolCalls,
                at: int = 0) -> list[tuple[str, str]]:
    """What each call of her turn of `rounds` came to, `call` made before its step `at`."""
    model = Interrupted(call, rounds, at)
    services.register(Inference, model)
    response = client.post(f"/api/chats/{chat}/messages", json={"text": "go on"})
    assert response.status_code == 200, response.text
    assert len(model.prompts) > at
    return model.results()


def test_a_drop_whose_chat_is_filed_lands_in_the_project_once(box: Box, db_url: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat, own = loose(client, db_url)

    filing, drop = in_order(
        db_url, lambda: file(client, chat, project),
        lambda: client.post(f"/api/chats/{chat}/links", json={"kind": "site", "url": "https://example.org/a", "title": "c-link"}),
        bench=own)

    assert (filing.status_code, drop.status_code) == (200, 200), (filing.text, drop.text)
    got = ChatDropped.model_validate(drop.json())
    assert got.bench_id == project
    assert [i for i, t in titles(client, project).items() if t == "c-link"] == [got.piece_id]
    assert "c-link" not in titles(client, own).values()
    assert under(client, chat)[got.turn_id] == [got.piece_id]


def test_a_drop_into_a_bench_a_person_closed_is_refused(box: Box, db_url: str) -> None:
    client = box(ALANA)
    chat, own = loose(client, db_url)

    closing, drop = in_order(
        db_url, lambda: client.post(f"/api/benches/{own}/close"),
        lambda: client.post(f"/api/chats/{chat}/links", json={"kind": "site", "url": "https://example.org/a"}),
        bench=own)

    assert (closing.status_code, drop.status_code, drop.json()["code"]) == (200, 410, "closed"), drop.text
    assert list(titles(client, own).values()) == ["c-a", "c-b"]


def test_her_adds_go_on_in_the_project_once_each_and_her_answer_lands_in_the_chat(
        box: Box, db_url: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat, own = loose(client, db_url)

    got = interrupted(client, chat, lambda: file(client, chat, project), ToolCalls((adds("c-one"), adds("c-two"))),
                      ToolCalls((adds("c-three"),)))

    assert got == [("add-c-one", "ok"), ("add-c-two", "ok"), ("add-c-three", "ok")]
    assert chat_of(client, chat).bench_id == project
    assert list(titles(client, project).values()) == [
        "p-roof", "p-floor", "p-door", "c-a", "c-b", "c-one", "c-two", "c-three"]
    assert list(titles(client, own).values()) == ["c-a", "c-b"]
    talks = ChatConversations.model_validate(client.get(f"/api/chats/{chat}/conversations").json()).talks
    assert talks[-1].turns[-1].text == OK.text


def test_what_her_turn_made_before_the_filing_and_after_it_is_on_the_project(
        box: Box, db_url: str) -> None:
    """The chat has no bench until her first add, so the turn's tools began with none."""
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat = new_chat(client)
    before = settled(detail(client, project).pieces)

    got = interrupted(client, chat, lambda: file(client, chat, project), ToolCalls((adds("c-one"),)),
                      ToolCalls((adds("c-two"), called("bench_remove", piece_id=1))), ToolCalls((called("bench_read"),)), at=1)

    assert got == [("add-c-one", "ok"), ("add-c-two", "ok"), ("bench_remove", "filed"), ("bench_read", "ok")]
    assert settled(detail(client, project).pieces)[:3] == before
    assert list(titles(client, project).values())[3:] == ["c-one", "c-two"]


@pytest.mark.parametrize("change", [
    called("bench_edit", "change", piece_id=2, base_version=1, title="hers", body="hers"),
    called("bench_remove", "change", piece_id=2),
    called("bench_undo", "change", seq=2),
    called("bench_rename", "change", title="hers"),
    adds("change", links=[{"kind": "part_of", "to": 2}]),
    called("bench_add", "change", kind="facts", title="hers", body=json.dumps({"items": [
        {"kind": "choice", "name": "strap", "label": "Strap", "value": "flat", "source": "seen", "piece": 2}]})),
], ids=["edit", "remove", "undo", "rename", "linked-add", "citing-add"])
def test_a_call_that_may_mean_the_closed_bench_leaves_the_project_as_it_was(
        box: Box, db_url: str, change: ToolCall) -> None:
    """Refused as the closed bench refuses it, again after a clean add has gone through, and again in the round that reads
    the project, whose calls were all asked for before she had seen it."""
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat, _ = loose(client, db_url)
    before, name = settled(detail(client, project).pieces), detail(client, project).bench.title
    again = [ToolCall(f"{change.id}-{n}", change.name, change.arguments) for n in (1, 2)]

    got = interrupted(client, chat, lambda: file(client, chat, project), ToolCalls((called("bench_read", "read"),)),
                      ToolCalls((change,)), ToolCalls((adds("c-new"), again[0])),
                      ToolCalls((called("bench_read", "reread"), again[1])), at=1)

    assert got == [("read", "ok"), (change.id, "filed"), ("add-c-new", "ok"), (again[0].id, "filed"), ("reread", "ok"),
                   (again[1].id, "filed")]
    after = detail(client, project)
    assert (settled(after.pieces)[:3], after.bench.title) == (before, name)
    assert [p.title for p in after.pieces][3:] == ["c-a", "c-b", "c-new"]


def test_once_she_has_read_the_project_its_own_ids_work(box: Box, db_url: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat, _ = loose(client, db_url)

    got = interrupted(client, chat, lambda: file(client, chat, project), ToolCalls((called("bench_remove", "old", piece_id=2),)),
                      ToolCalls((called("bench_read"),)),
                      ToolCalls((called("bench_edit", piece_id=COPIED, base_version=1, title="c-b2", body="new"),)))

    assert got == [("old", "filed"), ("bench_read", "ok"), ("bench_edit", "ok")]
    assert titles(client, project)[COPIED] == "c-b2"


def test_a_bench_a_person_closed_refuses_her_as_before(box: Box, db_url: str) -> None:
    client = box(ALANA)
    chat, own = loose(client, db_url)

    got = interrupted(client, chat, lambda: client.post(f"/api/benches/{own}/close"), ToolCalls((adds("c-one"),)),
                      ToolCalls((called("bench_remove", piece_id=2),)))

    assert got == [("add-c-one", "closed"), ("bench_remove", "closed")]
    assert chat_of(client, chat).bench_id == own
    assert list(titles(client, own).values()) == ["c-a", "c-b"]
