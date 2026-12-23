"""The interactive kind: what its body may be (`workshop.interactive`), how the mark of a page written from outside words
follows it through adds, edits and undos, that a job's worker cannot make one, and that its frame is served sealed."""

import asyncio
from pathlib import Path

import pytest
from starlette.applications import Starlette
from starlette.testclient import TestClient

from ashley import services
from ashley.inference.model import ToolCall, ToolResult
from ashley.tools import tainted
from ashley.tools.bench_tools import BenchTools
from ashley.tools.job_scope import JobScope
from ashley.tools.tools import Catalogue, Tools
from ashley.web import static
from ashley.workshop import rules
from ashley.workshop.commands import Add, Command, Edit, Undo
from ashley.workshop.decide import Accepted, Refused, replay
from ashley.workshop.model import HER, By, Piece, Text
from ashley.workshop.new_version import add_version
from ashley.workshop.workshop import Workshop
from bench_tools_support import FakeWorkshop
from test_bench_jobs_route import job
from test_bench_tools import CONFIG, OWNER, piece

ALANA = By(7)
OUTSIDE = By(None, outside=True)
RULES = rules.load()
PAGE = "<input type=range><output></output><script>1</script>"
OTHER = "<p>two</p>"


def outcome(body: str) -> str:
    got = replay((Add(ALANA, "interactive", Text("t", body), "medium"),), RULES)[-1]
    if isinstance(got, Refused):
        return got.reason
    assert isinstance(got, Accepted)
    return "ok"


@pytest.mark.parametrize("body", ["", PAGE, "<canvas></canvas>", "<script>draw()</script>",
                                  "<!doctype html><html><head><style>p{}</style></head><body><p>x</p></body></html>"])
def test_a_page_with_something_on_it_is_kept(body: str) -> None:
    assert outcome(body) == "ok"


@pytest.mark.parametrize("body", ["just words", "<style>p{}</style>", "<html><head></head><body></body></html>",
                                  "<script>  </script>", "<p>x</p><script>unclosed()", "<p>x</p><style>p{"])
def test_a_body_that_is_no_page_is_refused(body: str) -> None:
    assert outcome(body) == "bad_interactive"


L = '<link rel=preconnect href=https://a.example>'


@pytest.mark.parametrize("refused", [
    L, "<LINK>", f"<svg>{L}</svg>", f"<template>{L}</template>", "<iframe></iframe>",
    "<iframe srcdoc='<a href=https://a.example>x</a>'></iframe>",
])
def test_a_page_with_a_link_or_a_nested_frame_is_refused(refused: str) -> None:
    assert outcome("<p>x</p>" + refused) == "bad_interactive"


@pytest.mark.parametrize("text", [
    f"<!-- {L} -->", f"<script>const s = '{L}'</script>", f"<style>{L}</style>", f"<p title='{L}'>x</p>",
    "<a href=https://a.example>link</a>",
])
def test_a_link_that_is_only_text_is_kept(text: str) -> None:
    assert outcome("<p>x</p>" + text) == "ok"


def test_the_longest_page_is_the_kinds_limit() -> None:
    limit = RULES.kinds["interactive"].max_chars
    assert outcome("<p>" + "x" * (limit - 3)) == "ok"
    assert outcome("<p>" + "x" * (limit - 2)) == "too_long"


def marks(*commands: Command) -> list[bool]:
    """The first piece's mark after each command."""
    got = replay(commands, RULES)
    assert [d for d in got if isinstance(d, Refused)] == []
    return [d.state.pieces[0].outside for d in got if isinstance(d, Accepted)]


def add(by: By, body: str = PAGE) -> Add:
    return Add(by, "interactive", Text("t", body), "medium")


def edit(by: By, base: int, body: str, title: str = "t") -> Edit:
    return Edit(by, 1, base, Text(title, body))


def test_one_edit_from_outside_words_marks_the_page_and_no_later_edit_or_undo_unmarks_it() -> None:
    assert marks(add(HER), edit(OUTSIDE, 1, OTHER), edit(HER, 2, PAGE), Undo(HER, 3), Undo(HER, 2)) == [
        False, True, True, True, True]
    assert marks(add(OUTSIDE), edit(HER, 1, OTHER), edit(ALANA, 2, PAGE)) == [True, True, True]


@pytest.mark.parametrize(("title", "body", "mark"), [("renamed", PAGE, True), ("t", OTHER, False)])
def test_a_persons_new_version_keeps_the_mark_only_on_a_body_left_unchanged(title: str, body: str, mark: bool) -> None:
    shop = FakeWorkshop()
    old = piece(3, PAGE)
    shop.pieces = (Piece(3, "interactive", Text("t", PAGE), 1, old.place, 3, outside=True),)
    services.register(Workshop, shop)
    asyncio.run(add_version(OWNER, 4, 3, ALANA, Text(title, body), RULES))
    added = shop.applied[0][2]
    assert isinstance(added, Add) and added.by.outside is mark


def test_a_page_she_adds_in_a_tainted_turn_is_marked_and_reading_it_taints() -> None:
    shop = FakeWorkshop()
    services.register(Workshop, shop)
    bench = BenchTools(OWNER.household_id, OWNER.person_id, 4, RULES, CONFIG)

    async def scenario() -> ToolResult:
        with tainted.bound("read_page"):
            await bench.call(ToolCall("a", "bench_add", {"kind": "interactive", "title": "t", "body": PAGE}))
        made = piece(3, PAGE)
        shop.pieces = (Piece(3, "interactive", made.text, 1, made.place, 3, outside=True),)
        return await bench.call(ToolCall("r", "bench_read_piece", {"piece_id": 3}))

    read = asyncio.run(scenario())
    added = shop.applied[0][2]
    assert isinstance(added, Add) and added.by.outside
    assert read.outside


class Inner(Tools):
    def __init__(self) -> None:
        self.called: list[str] = []

    async def catalogue(self) -> Catalogue:
        return Catalogue((), None)

    async def call(self, call: ToolCall) -> ToolResult:
        self.called.append(str(call.arguments.get("kind")))
        return ToolResult(call.id, "{}")


def test_a_job_cannot_make_an_interactive_piece_and_is_told_why() -> None:
    inner = Inner()
    scope = JobScope(inner, job(4, OWNER.person_id))
    refused = asyncio.run(scope.call(ToolCall("a", "bench_add", {"kind": "interactive", "title": "t", "body": PAGE})))
    assert refused.is_error and refused.content.startswith("not_for_a_job: a job cannot make an interactive piece")
    asyncio.run(scope.call(ToolCall("b", "bench_add", {"kind": "note", "title": "t", "body": "b"})))
    assert inner.called == ["note"]


FRAME = Path(__file__).parents[1] / "web" / "src" / "frame" / static.FRAME


def test_the_frame_is_served_under_its_sealing_policy_and_no_other_file_is(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<p>app</p>")
    (tmp_path / static.FRAME).write_bytes(FRAME.read_bytes())
    app = Starlette()
    assert static.mount_client(app, tmp_path)
    client = TestClient(app)
    frame = client.get(f"/{static.FRAME}")
    policy = [part.strip() for part in frame.headers["content-security-policy"].split(";")]
    assert policy == ["default-src 'none'", "script-src 'unsafe-inline'", "style-src 'unsafe-inline'",
                      "img-src data: blob:", "font-src data:", "media-src data: blob:", "form-action 'none'",
                      "base-uri 'none'", "frame-ancestors 'self'", "sandbox allow-scripts"]
    assert frame.headers["referrer-policy"] == "no-referrer"
    again = client.get(f"/{static.FRAME}", headers={"if-none-match": frame.headers["etag"]})
    assert again.status_code == 304 and "sandbox allow-scripts" in again.headers["content-security-policy"]
    assert "content-security-policy" not in client.get("/").headers


def test_the_frame_holds_her_page_in_a_scripts_only_sandbox_behind_the_prelude() -> None:
    text = FRAME.read_text()
    assert text.count("setAttribute('sandbox', 'allow-scripts')") == 1
    assert "allow-same-origin" not in text
    assert '${NO_PREFETCH}<script>${PRELUDE}<\\/script><style>${style}</style>${html}`' in text
    assert '<meta http-equiv="x-dns-prefetch-control" content="off">' in text
    for name in ("RTCPeerConnection", "webkitRTCPeerConnection", "WebTransport"):
        assert f"'{name}'" in text
