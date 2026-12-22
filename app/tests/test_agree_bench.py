"""An OK acts only on the bench it was given for, through the real app over a real database with the model scripted: a
held bench call agreed to on another bench is not run and that bench's piece with the same number stays as it was,
whether the yes is a tap or typed; on the bench it was held on it runs; a call that works no bench runs wherever the yes
lands. `bench_propose_install` is the call held, since a tainted turn with no judge holds it by itself."""

from collections.abc import Generator
from typing import Any

import pytest
from ashley import services
from ashley.home_assistant.homes import Homes
from ashley.inference.model import ToolCall, ToolCalls, ToolResults
from automations_support import FakeHouse
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar
from homes_support import AnyHousehold
from httpx2 import Response
from install_support import body
from respond_support import ALANA, wired as wired
from test_chat_agree import OK, PASTED, Rig, rig as rig

INSTALL = ToolCall("c1", "bench_propose_install", {"piece_id": 1, "base_version": 1, "enabled": True})
LAMP = ToolCall("c2", "switch", {"lamp": "hall"})


@pytest.fixture(autouse=True)
def house(rig: Rig) -> Generator[None]:
    services.register(Homes, AnyHousehold(FakeHouse().house()))
    yield
    services.unregister(Homes)


def project_of(rig: Rig, title: str) -> int:
    """A project of Alana's whose piece 1 is an automation at version 1."""
    client = rig.signed_in(ALANA)
    bench = int(client.post("/api/benches", json={"title": title}).json()["id"])
    added = client.post(f"/api/benches/{bench}/commands",
                        json={"type": "add", "kind": "automation", "title": title, "body": body(alias=title)})
    assert added.status_code == 200 and added.json()["piece_id"] == 1, added.text
    return bench


def _chat_on(rig: Rig, bench: int, title: str = "Shed") -> int:
    chat = rig.chat(title)
    scalar(rig.url, "UPDATE chats SET bench_id = %s WHERE id = %s RETURNING id", (bench, chat))
    return chat


def loose_chat(rig: Rig) -> int:
    """A chat on its own unlisted bench, whose piece 1 is an automation."""
    bench = project_of(rig, "Own")
    scalar(rig.url, "UPDATE benches SET listed = false WHERE id = %s RETURNING id", (bench,))
    return _chat_on(rig, bench)


def _hold(rig: Rig, path: str, *calls: ToolCall, first: tuple[ToolCall, ...] = ()) -> int:
    """Her turn on `path` makes the calls of `first` and then holds `calls`; the conversation it was held in."""
    rig.wired.inference.script = [*(ToolCalls((c,)) for c in first), ToolCalls(calls), OK]
    response = rig.signed_in(ALANA).post(path, json={"text": "see this", "attachment": PASTED})
    assert response.status_code == 200, response.text
    assert len(response.json()["receipts"]["held"]) == len(calls)
    return int(response.json()["conversation_id"])


def say(chat: int) -> str:
    return f"/api/chats/{chat}/messages"


def file_chat(rig: Rig, chat: int, project: int) -> Response:
    return rig.signed_in(ALANA).post(f"/api/chats/{chat}/file", json={"project": project})


def _file(rig: Rig, chat: int, project: int) -> None:
    assert file_chat(rig, chat, project).status_code == 200


def _tap(rig: Rig) -> list[str]:
    """The tap on what waits; what became of each call."""
    got = rig.tap(rig.proposal)
    assert got.status_code == 200, got.text
    return [c["status"] for c in got.json()["agreed"]["carried"]]


def _type_yes(rig: Rig, path: str) -> str:
    """The person says yes on `path` and she calls `carry_out`; what it told her."""
    rig.wired.inference.script = [ToolCalls((ToolCall("y1", "carry_out", {}),)), OK]
    response = rig.signed_in(ALANA).post(path, json={"text": "yes, do it"})
    assert response.status_code == 200, response.text
    results = [r for m in rig.wired.inference.prompts[-1].messages if isinstance(m, ToolResults) for r in m.results]
    return next(r.content for r in results if r.call_id == "y1")


def seen(rig: Rig, bench: int) -> dict[str, Any]:
    """The bench as its page reads it: its pieces, what is proposed on them and its log."""
    response = rig.signed_in(ALANA).get(f"/api/benches/{bench}")
    assert response.status_code == 200
    return response.json()


def test_a_tap_after_the_chat_is_filed_leaves_the_projects_piece_of_the_same_number(rig: Rig) -> None:
    project, chat = project_of(rig, "Garage"), loose_chat(rig)
    _hold(rig, say(chat), INSTALL)
    _file(rig, chat, project)
    before = seen(rig, project)
    got = _tap(rig)
    assert seen(rig, project) == before and got == ["not_run"]


def test_a_tap_on_what_was_held_where_her_page_had_moved_leaves_the_chats_own_piece(rig: Rig) -> None:
    moved_to, project = project_of(rig, "Porch"), project_of(rig, "Garage")
    talk = _hold(rig, "/api/chat/messages", INSTALL,
                 first=(ToolCall("m1", "move_page", {"to": "bench", "bench_id": moved_to}),))
    chat = rig.signed_in(ALANA).post(f"/api/chat/conversations/{talk}/chat").json()["id"]
    _file(rig, chat, project)
    before = seen(rig, project), seen(rig, moved_to)
    got = _tap(rig)
    assert (seen(rig, project), seen(rig, moved_to)) == before and got == ["not_run"]


def test_a_typed_yes_after_the_chat_is_filed_leaves_the_projects_piece_of_the_same_number(rig: Rig) -> None:
    project, chat = project_of(rig, "Garage"), loose_chat(rig)
    _hold(rig, say(chat), INSTALL)
    _file(rig, chat, project)
    before = seen(rig, project)
    told = _type_yes(rig, say(chat))
    assert seen(rig, project) == before and "not run" in told


def test_a_typed_yes_in_a_chat_on_another_bench_leaves_that_benchs_piece(rig: Rig) -> None:
    held_on, other = project_of(rig, "Porch"), project_of(rig, "Garage")
    _hold(rig, say(_chat_on(rig, held_on)), INSTALL)
    elsewhere = _chat_on(rig, other, "Lamp")
    before = seen(rig, other)
    told = _type_yes(rig, say(elsewhere))
    assert seen(rig, other) == before and "not run" in told


@pytest.mark.parametrize("typed", [False, True])
def test_a_yes_on_the_bench_it_was_held_on_runs_it(rig: Rig, typed: bool) -> None:
    bench = project_of(rig, "Porch")
    chat = _chat_on(rig, bench)
    _hold(rig, say(chat), INSTALL)
    before = seen(rig, bench)
    if typed:
        assert "not run" not in _type_yes(rig, say(chat))
    else:
        assert _tap(rig) == ["ran"]
    assert before["pieces"][0]["automation"]["install_proposal"] is None
    assert seen(rig, bench)["pieces"][0]["automation"]["install_proposal"] is not None


def test_the_other_calls_of_a_proposal_still_run_when_its_bench_call_does_not(rig: Rig) -> None:
    project, chat = project_of(rig, "Garage"), loose_chat(rig)
    _hold(rig, say(chat), INSTALL, LAMP)
    _file(rig, chat, project)
    before = seen(rig, project)
    got = _tap(rig)
    assert got == ["not_run", "ran"] and [c.name for c in rig.tools.ran] == ["switch"]
    assert seen(rig, project) == before


@pytest.mark.parametrize("typed", [False, True])
def test_a_proposal_stored_before_benches_were_kept_runs_its_lamp_and_not_its_bench_call(rig: Rig, typed: bool) -> None:
    bench = project_of(rig, "Porch")
    chat = _chat_on(rig, bench)
    _hold(rig, say(chat), INSTALL, LAMP)
    scalar(rig.url, "UPDATE proposals SET payload = payload #- '{calls,0,bench}' #- '{calls,1,bench}' RETURNING id")
    before = seen(rig, bench)["pieces"]
    if typed:
        assert _type_yes(rig, say(chat)).count("not run") == 1
    else:
        assert _tap(rig) == ["not_run", "ran"]
    assert [c.name for c in rig.tools.ran] == ["switch"] and seen(rig, bench)["pieces"] == before
