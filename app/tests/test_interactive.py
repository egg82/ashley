"""The interactive kind: what its body may be (`workshop.interactive`), how the mark of a page written from outside words
follows it through adds, edits and undos, that a job's worker cannot make one, and that its frame is served sealed."""

import asyncio
from pathlib import Path

import pytest
from starlette.applications import Starlette
from starlette.testclient import TestClient

from ashley import services
from ashley.db.pool import PoolDatabase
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
from ashley.workshop.postgres import PostgresWorkshop
from ashley.workshop.workshop import Workshop
from bench_tools_support import FakeWorkshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import run
from test_bench_jobs_route import job
from test_bench_tools import CONFIG, OWNER, piece
from test_workshop_postgres import people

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


def test_one_edit_from_outside_words_marks_the_page_and_neither_her_edit_nor_an_undo_unmarks_it() -> None:
    assert marks(add(HER), edit(OUTSIDE, 1, OTHER), edit(HER, 2, PAGE), Undo(HER, 3), Undo(HER, 2)) == [
        False, True, True, True, True]
    assert marks(add(OUTSIDE), edit(HER, 1, OTHER)) == [True, True]


def test_a_persons_own_change_of_the_body_takes_the_mark_off_and_undoing_it_puts_it_back() -> None:
    assert marks(add(OUTSIDE), edit(ALANA, 1, OTHER), Undo(ALANA, 2)) == [True, False, True]
    assert marks(add(OUTSIDE), edit(ALANA, 1, PAGE, "renamed")) == [True, True]
    assert marks(add(OUTSIDE), edit(ALANA, 1, OTHER), edit(OUTSIDE, 2, PAGE)) == [True, False, True]


def test_no_other_kinds_mark_comes_off() -> None:
    got = replay((Add(OUTSIDE, "note", Text("t", "a"), "medium"), edit(ALANA, 1, "b")), RULES)
    assert got[-1].state.pieces[0].outside


def test_the_mark_and_its_return_are_the_same_in_the_stored_bench(db_url: str) -> None:
    alana = people(db_url)[0]

    async def scenario() -> None:
        database = PoolDatabase(db_url)
        await database.open()
        try:
            stored = PostgresWorkshop(database, RULES)
            bench = (await stored.open(alana, "desk")).id

            async def marked() -> bool:
                return (await stored.read(alana, bench)).pieces[0].outside

            await stored.apply(alana, bench, add(OUTSIDE))
            assert await marked()
            took = await stored.apply(alana, bench, edit(By(alana.person_id), 1, OTHER))
            assert not await marked()
            await stored.apply(alana, bench, Undo(By(alana.person_id), took.seq))
            assert await marked()
        finally:
            await database.close()

    run(scenario())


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
    assert '<script>${PRELUDE}<\\/script><style>${style}</style>${html}`' in text
    for name in ("RTCPeerConnection", "webkitRTCPeerConnection", "WebTransport"):
        assert f"'{name}'" in text
