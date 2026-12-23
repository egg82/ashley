""""This one" on a model piece: a Point at a part by name is accepted only on a model, kept by the codec and on the
bench as its part pointer; her bench_point takes only a part its latest run reported; a chat message's pointing and
part reach her note and are never stored."""

import json
from collections.abc import Generator, Mapping
from datetime import UTC, datetime
from typing import Any

import pytest
from ashley import services
from ashley.files.memory import MemoryStore
from ashley.files.store import ObjectStore
from ashley.api.chats_models import ChatSummary
from ashley.inference.inference import Inference
from ashley.inference.model import ToolCall, ToolCalls
from ashley.inference.reply import Reply
from ashley.main import create_app
from ashley.people.people import People
from ashley.conversations.inflight import InFlight
from ashley.runs.model import BenchRun, Output, Run
from ashley.runs.runs import NullRuns, Runs
from ashley.settings import Settings
from ashley.workshop import rules as workshop_rules
from ashley.workshop.bench_file import add_file
from ashley.workshop.codec import decode_command, decode_effect, encode_command, encode_effect
from ashley.workshop.commands import Add, Edit, Point, Pointed
from ashley.workshop.decide import Accepted, Refused, replay
from ashley.workshop.model import HER, By, Owner, Text
from ashley.workshop import reader
from ashley.workshop.reader import Passage
from ashley.workshop.rules import MODEL_LANGUAGE, Kind, Rules
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from fastapi.testclient import TestClient
from look_pictures_support import noise
from respond_support import ALANA, Fakes, asked_last, wired as wired
from test_workshop_routes import PUBLIC, As, seeded

MODEL = Kind("model", "stored", "Model", 500, "code", MODEL_LANGUAGE)
SCRIPT = Kind("code", "stored", "Code", 500, "code", "python")
READER = Kind("reader", "stored", "Reader", 500, "reader")
NOTE = Kind("note", "stored", "Note", 100)
RULES = Rules({"model": MODEL, "code": SCRIPT, "reader": READER, "note": NOTE}, max_pieces=5, title_max_chars=20,
              recent_commands=10, undo_window=100)
ALANA_BY = By(7)


def _last(kind: str, point: Point) -> Accepted | Refused:
    body = reader.body_of("https://a.example/x", "T", "first line") if kind == "reader" else "x"
    *_, got = replay((Add(ALANA_BY, kind, Text("t", body)), point), RULES)
    return got


def test_a_part_is_pointed_at_on_a_model_and_refused_not_model_on_any_other_kind() -> None:
    got = _last("model", Point(HER, 1, 1, None, "gusset"))
    assert isinstance(got, Accepted) and got.effect == Pointed(1, 1, None, "gusset")
    for kind in ("code", "reader", "note"):
        refused = _last(kind, Point(HER, 1, 1, None, "gusset"))
        assert isinstance(refused, Refused) and refused.reason == "not_model", kind


def test_a_model_takes_its_pointer_away_but_no_passage_and_a_stale_part_is_refused() -> None:
    cleared = _last("model", Point(HER, 1, 1, None, None))
    assert isinstance(cleared, Accepted) and cleared.effect == Pointed(1, 1, None, None)
    passage = _last("model", Point(HER, 1, 1, Passage(0, 0, 1), None))
    assert isinstance(passage, Refused) and passage.reason == "not_reader"
    refused = _last("note", Point(HER, 1, 1, None, None))
    assert isinstance(refused, Refused) and refused.reason == "not_reader"
    *_, stale = replay((Add(ALANA_BY, "model", Text("t", "x")), Edit(ALANA_BY, 1, 1, Text("t", "y")),
                        Point(HER, 1, 1, None, "gusset")), RULES)
    assert isinstance(stale, Refused) and stale.reason == "stale_base"


def test_the_codec_keeps_a_part_and_reads_a_point_logged_before_parts_as_none() -> None:
    point, pointed = Point(HER, 3, 2, None, "top plate"), Pointed(3, 2, None, "top plate")
    assert decode_command(encode_command(point), HER) == point and decode_effect(encode_effect(pointed)) == pointed
    old_point = {k: v for k, v in encode_command(Point(HER, 3, 2, Passage(0, 1, 2))).items() if k != "part"}
    old_pointed = {k: v for k, v in encode_effect(Pointed(3, 2, Passage(0, 1, 2))).items() if k != "part"}
    assert decode_command(old_point, HER) == Point(HER, 3, 2, Passage(0, 1, 2), None)
    assert decode_effect(old_pointed) == Pointed(3, 2, Passage(0, 1, 2), None)


# --- through the app ------------------------------------------------------------------------------------------------

NOW = datetime(2026, 12, 1, tzinfo=UTC)
PARTS = ("top plate", "gusset", "wall plate")


def _report_run(bench: int, piece: int) -> Run:
    parts = [{"name": n, "volume": 1.0, "bbox": {"min": [0, 0, i], "max": [1, 1, i + 1]}} for i, n in enumerate(PARTS)]
    report = {"unit": "mm", "parts": parts, "triangles": 0, "checks": []}
    output = Output("ran", 0, "", "", False, {"out/report.json": json.dumps(report)}, ())
    return Run(1, ALANA.household_id, None, None, None, "build123d", "s", "", {}, NOW, NOW, output,
               BenchRun(bench, 1, piece, 1))


class _Ran(NullRuns):
    def __init__(self) -> None:
        self.latest: dict[int, Run] = {}

    async def last_on_bench(self, household_id: int, bench_id: int) -> Mapping[int, Run]:
        return {p: r for p, r in self.latest.items() if r.bench is not None and r.bench.bench_id == bench_id}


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


def _calls(*calls: tuple[str, dict[str, Any]]) -> ToolCalls:
    return ToolCalls(tuple(ToolCall(f"c{i}-{name}", name, args) for i, (name, args) in enumerate(calls)))


def _chat_with_a_model(client: TestClient, wired: Fakes) -> tuple[ChatSummary, int, int]:
    chat = ChatSummary.model_validate(client.post("/api/chats", json={"title": "Bracket"}).json())
    wired.inference.script = [_calls(("bench_add", {"kind": "model", "title": "Bracket", "body": "show()"})),
                              Reply(spoken="Done.", text="Done.")]
    assert client.post(f"/api/chats/{chat.id}/messages", json={"text": "make a bracket"}).status_code == 200
    detail = client.get("/api/chats").json()
    bench = next(c["bench_id"] for c in detail["chats"] if c["id"] == chat.id)
    piece = client.get(f"/api/benches/{bench}").json()["pieces"][0]["id"]
    return chat, bench, piece


def _say(client: TestClient, wired: Fakes, chat: int, extra: dict[str, Any]) -> tuple[int, str]:
    wired.inference.script = [Reply(spoken="ok", text="ok")]
    response = client.post(f"/api/chats/{chat}/messages", json={"text": "thicker here", **extra})
    return response.status_code, asked_last(wired.inference.prompts[-1]).text


def test_a_chat_messages_pointing_and_part_reach_her_note_and_are_not_stored(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    chat, _, piece = _chat_with_a_model(alana, wired)
    status, asked = _say(alana, wired, chat.id, {"pointing": piece, "part": "gusset"})
    assert status == 200 and f'part named "gusset" of piece {piece}' in asked and '"Bracket"' in asked
    status, asked = _say(alana, wired, chat.id, {"pointing": piece})
    assert status == 200 and f"pointing at piece {piece}" in asked and "part named" not in asked
    talks = alana.get(f"/api/chats/{chat.id}/conversations").json()["talks"]
    assert [t["text"] for c in talks for t in c["turns"] if t["author"] == "person"][-2:] == ["thicker here"] * 2


def test_a_chat_pointing_at_a_piece_not_on_its_bench_is_dropped_and_part_alone_is_ignored(signed_in: As,
                                                                                           wired: Fakes) -> None:
    alana = signed_in(ALANA)
    chat, _, piece = _chat_with_a_model(alana, wired)
    for extra in ({"pointing": piece + 50, "part": "gusset"}, {"part": "gusset"}):
        status, asked = _say(alana, wired, chat.id, extra)
        assert status == 200 and "pointing" not in asked, extra
    assert alana.post(f"/api/chats/{chat.id}/messages", json={"text": "x", "pointing": piece, "part": ""}).status_code == 422


def test_her_point_at_a_region_takes_a_look_first_and_is_the_pieces_region_pointer(signed_in: As,
                                                                                    wired: Fakes) -> None:
    alana = signed_in(ALANA)
    chat, bench, model = _chat_with_a_model(alana, wired)
    services.register(ObjectStore, MemoryStore())
    owner = Owner(ALANA.household_id, ALANA.id)
    assert alana.portal is not None
    alana.portal.call(add_file, owner, bench, HER, noise((64, 48)), "plan.png", "image/png", workshop_rules.load())
    image = model + 1
    area = {"x": 0.5, "y": 0.25, "w": 0.25, "h": 0.5}
    point = ("bench_point", {"piece_id": image, "quote": "", "region": area})

    def shown() -> dict[str, Any]:
        return alana.get(f"/api/benches/{bench}").json()["pieces"][1]

    def turn(*calls: tuple[str, dict[str, Any]]) -> None:
        wired.inference.script = [_calls(*calls), Reply(spoken="ok", text="ok")]
        assert alana.post(f"/api/chats/{chat.id}/messages", json={"text": "where?"}).status_code == 200

    turn(point)
    assert shown()["region_pointer"] is None
    turn(("bench_look", {"piece_id": image}))
    turn(("bench_point", {"piece_id": image, "quote": "", "region": {**area, "w": 0.01}}),
         ("bench_point", {"piece_id": model, "quote": "", "region": area}))
    assert shown()["region_pointer"] is None
    turn(point)
    pointer = shown()["region_pointer"]
    assert {k: pointer[k] for k in area} == area
    cleared = {"type": "clear_point", "piece_id": image, "base_version": shown()["piece_version"]}
    assert alana.post(f"/api/benches/{bench}/commands", json=cleared).status_code == 200
    assert shown()["region_pointer"] is None
    turn(point)
    assert shown()["region_pointer"] is not None
    edit = {"type": "edit", "piece_id": image, "base_version": shown()["piece_version"], "title": "New", "body": shown()["body"]}
    assert alana.post(f"/api/benches/{bench}/commands", json=edit).status_code == 200
    assert shown()["piece_version"] == 2 and shown()["region_pointer"] is None
    services.unregister(ObjectStore)


def test_her_point_at_a_reported_part_is_the_pieces_part_pointer_until_it_changes(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    chat, bench, piece = _chat_with_a_model(alana, wired)
    runs = _Ran()
    runs.latest[piece] = _report_run(bench, piece)
    services.register(Runs, runs)
    wired.inference.script = [_calls(("bench_point", {"piece_id": piece, "quote": "", "part": "nope"}),
                                     ("bench_point", {"piece_id": piece, "quote": "", "part": "gusset"})),
                              Reply(spoken="This one.", text="This one.")]
    assert alana.post(f"/api/chats/{chat.id}/messages", json={"text": "which part?"}).status_code == 200
    [shown] = alana.get(f"/api/benches/{bench}").json()["pieces"]
    assert shown["part_pointer"]["part"] == "gusset" and shown["pointer"] is None
    recent = alana.get(f"/api/benches/{bench}").json()["recent"]
    assert [(c["seq"], c["outcome"]) for c in recent if c["type"] == "point"] == [(shown["part_pointer"]["seq"], "accepted")]
    edit = {"type": "edit", "piece_id": piece, "base_version": shown["piece_version"], "title": "Bracket", "body": "y"}
    assert alana.post(f"/api/benches/{bench}/commands", json=edit).status_code == 200
    assert alana.get(f"/api/benches/{bench}").json()["pieces"][0]["part_pointer"] is None
    services.unregister(Runs)


def test_her_point_at_lines_is_the_pieces_line_pointer_until_it_changes(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    chat, bench, model = _chat_with_a_model(alana, wired)
    wired.inference.script = [_calls(("bench_add", {"kind": "code", "title": "Script", "body": "one\ntwo\nthree"})),
                              _calls(("bench_point", {"piece_id": model + 1, "quote": "two\nthree"})),
                              Reply(spoken="Here.", text="Here.")]
    assert alana.post(f"/api/chats/{chat.id}/messages", json={"text": "which lines?"}).status_code == 200
    shown = alana.get(f"/api/benches/{bench}").json()["pieces"][1]
    pointer = shown["line_pointer"]
    assert (pointer["first"], pointer["last"]) == (2, 3) and shown["pointer"] is None and shown["part_pointer"] is None
    edit = {"type": "edit", "piece_id": shown["id"], "base_version": shown["piece_version"], "title": "Script", "body": "y"}
    assert alana.post(f"/api/benches/{bench}/commands", json=edit).status_code == 200
    assert alana.get(f"/api/benches/{bench}").json()["pieces"][1]["line_pointer"] is None
