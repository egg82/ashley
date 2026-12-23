"""A print piece (`workshop.print_piece`, `api.print_piece`) end to end against the fake Bambuddy: the name it holds is what
`printing_queue` answered, the queue entry is read on every ask, and a printer's numbers reach the card only while the
printer says the print it is on is that entry's."""

import asyncio
import json
from collections.abc import Generator
from dataclasses import dataclass
from uuid import uuid4

import pytest
from ashley import services
from ashley.api.person import person_signed_in
from ashley.api.print_piece_models import PrintShown
from ashley.bambuddy.client import Bambuddy
from ashley.bambuddy.printing import BambuddyPrinting
from ashley.connections.connections import Connections
from ashley.inference.model import ToolCall
from ashley.main import create_app
from ashley.people.model import Person
from ashley.printing.printing import Printing
from ashley.settings import Settings
from ashley.signin.model import SignedIn
from ashley.tools import printing_config
from ashley.tools.bench_look import BenchLookTools
from ashley.tools.printing_queue import PrintQueueTools
from ashley.workshop import rules
from ashley.workshop.commands import Add
from ashley.workshop.decide import EMPTY, Accepted, decide
from ashley.workshop.model import HER, Owner, Piece, Place, Text
from ashley.workshop.workshop import BenchNotFound, BenchView, Workshop
from bambuddy_support import FakeBambuddy, held, status
from bench_tools_support import FakeWorkshop
from fastapi.testclient import TestClient
from mail_bridge_support import logged
from respond_support import ALANA, HOME, SAM

PUBLIC = "https://ashley.test"
BENCH, PIECE = 4, 9
URL = f"/api/benches/{BENCH}/pieces/{PIECE}/print"
QUEUED_AT = "2026-11-20T00:00:00+00:00"
ITEM = 101
ARCHIVE = 77


@dataclass
class OwnedWorkshop(FakeWorkshop):
    """ALANA's bench: anyone else's read is the workshop's own not-found."""

    async def read(self, owner: Owner, bench_id: int) -> BenchView:
        if owner.person_id != ALANA.id:
            raise BenchNotFound(bench_id)
        return await super().read(owner, bench_id)


@dataclass
class World:
    fake: FakeBambuddy
    workshop: OwnedWorkshop


def body_of(item: int | str, queued_at: str) -> str:
    return json.dumps({"print": str(item), "queued_at": queued_at})


def holding(body: str) -> tuple[Piece, ...]:
    return (Piece(PIECE, "print", Text("Bracket", body), 1, Place(0, "medium"), PIECE),)


CURRENT: list[World] = []


def wire() -> None:
    w = CURRENT[0]
    services.register(Connections, held(HOME.id))
    services.register(Bambuddy, w.fake.client())
    services.register(Printing, BambuddyPrinting())
    services.register(Workshop, w.workshop)


def queue() -> dict[str, object]:
    """What her `printing_queue` answers for a print she sends."""
    tools = PrintQueueTools(HOME.id, printing_config.load())
    got = asyncio.run(tools.call(ToolCall("c1", "printing_queue", {"file_id": "2", "printer_id": "1"})))
    assert not got.is_error, got.content
    said: dict[str, object] = json.loads(got.content)
    return said


@pytest.fixture
def world() -> Generator[World]:
    CURRENT[:] = [World(FakeBambuddy(), OwnedWorkshop())]
    wire()
    said = queue()
    CURRENT[0].workshop.pieces = holding(body_of(str(said["item_id"]), str(said["queued_at"])))
    yield CURRENT[0]
    for interface in (Connections, Bambuddy, Printing, Workshop):
        services.unregister(interface)


def client(who: Person = ALANA) -> TestClient:
    app = create_app(Settings(database_url="", build_version="test", public_url=PUBLIC))
    app.dependency_overrides[person_signed_in] = lambda: SignedIn(1, who)
    wire()
    return TestClient(app, base_url=PUBLIC, headers={"origin": PUBLIC})


def shown(c: TestClient) -> PrintShown:
    got = c.get(URL)
    assert got.status_code == 200, got.text
    assert got.headers["cache-control"] == "no-store"
    return PrintShown.model_validate(got.json())


def start(world: World, on_printer: int | None = ARCHIVE) -> None:
    """A person starts the queued entry; the printer says it is on the archive `on_printer`."""
    world.fake.states[ITEM] = "printing"
    world.fake.entries[ITEM]["archive_id"] = ARCHIVE
    world.fake.answers["/api/v1/printers/1/status"] = {**status(), "current_archive_id": on_printer}


def reads(world: World, path: str) -> int:
    return sum(1 for seen, _, _ in world.fake.seen if seen == path)


def test_the_name_she_is_answered_is_a_body_and_nothing_else_is(world: World) -> None:
    def add(body: str) -> str:
        got = decide(EMPTY, Add(HER, "print", Text("Bracket", body), "medium"), rules.load())
        return "accepted" if isinstance(got, Accepted) else got.reason

    assert world.workshop.pieces[0].text.body == body_of(ITEM, QUEUED_AT)
    assert add(body_of(ITEM, QUEUED_AT)) == "accepted" and add("") == "accepted"
    for bad in ("101", json.dumps({"print": "101"}), body_of("../1", QUEUED_AT), body_of(ITEM, "yesterday"),
                body_of(ITEM, "2026-11-20T00:00:00"), json.dumps({"print": 101, "queued_at": QUEUED_AT}),
                json.dumps({"print": "101", "queued_at": QUEUED_AT, "percent": 40})):
        assert add(bad) == "bad_print", bad


def test_a_waiting_print_says_so_and_no_printer_is_read(world: World) -> None:
    got = shown(client())
    assert (got.state, got.print_name, got.printer_name) == ("queued", "bracket.gcode.3mf", "Workshop P1S")
    assert got.printer is None and got.ended_at is None and got.again_ms > 0
    assert reads(world, "/api/v1/printers/1/status") == 0


def test_a_printing_entry_carries_its_printers_own_numbers(world: World) -> None:
    start(world)
    got = shown(client())
    assert got.state == "printing" and got.printer is not None and got.again_ms > 0
    assert (got.printer.name, got.printer.percent, got.printer.minutes_left) == ("Shed X1C", 42.0, 95)


@pytest.mark.parametrize("on_printer", [ARCHIVE + 1, None])
def test_another_print_on_that_printer_is_never_shown_as_this_one(world: World, on_printer: int | None) -> None:
    start(world, on_printer)
    got = shown(client())
    assert (got.state, got.printer) == ("printing", None)


def test_an_entry_not_yet_linked_to_a_run_takes_no_printers_numbers(world: World) -> None:
    world.fake.states[ITEM] = "printing"
    assert shown(client()).printer is None


@pytest.mark.parametrize(("status_word", "state"), [("completed", "finished"), ("failed", "failed"),
                                                    ("cancelled", "cancelled"), ("skipped", "skipped")])
def test_an_ended_print_says_how_it_ended_and_asks_no_more(world: World, status_word: str, state: str) -> None:
    start(world)
    world.fake.states[ITEM] = status_word
    world.fake.entries[ITEM]["completed_at"] = "2026-11-20T03:00:00"
    got = shown(client())
    assert (got.state, got.again_ms, got.printer) == (state, 0, None)
    assert got.ended_at is not None and got.ended_at.isoformat() == "2026-11-20T03:00:00+00:00"
    assert reads(world, "/api/v1/printers/1/status") == 0


def test_a_removed_entry_and_a_reused_id_are_not_found(world: World) -> None:
    del world.fake.states[ITEM]
    got = shown(client())
    assert (got.state, got.again_ms, got.print_name) == ("not_found", 0, None)
    world.fake.states[ITEM] = "completed"
    world.fake.entries[ITEM]["created_at"] = "2026-11-21T09:00:00"
    got = shown(client())
    assert (got.state, got.print_name) == ("not_found", None)


def test_a_service_that_does_not_answer_and_a_key_turned_away_are_told_apart(world: World) -> None:
    c = client()
    world.fake.status = 503
    got = shown(c)
    assert got.state == "unreachable" and got.again_ms > 0
    world.fake.status = 200
    world.fake.forbidden.add(f"/api/v1/queue/{ITEM}")
    assert shown(c).state == "refused"


def test_the_printer_is_asked_for_again_on_every_read(world: World) -> None:
    c = client()
    start(world)
    shown(c)
    shown(c)
    assert reads(world, f"/api/v1/queue/{ITEM}") == 2 and reads(world, "/api/v1/printers/1/status") == 2


def test_another_persons_project_never_reaches_a_printer(world: World) -> None:
    before = len(world.fake.seen)
    assert client(SAM).get(URL).status_code == 404
    assert len(world.fake.seen) == before


def test_no_print_or_printer_name_is_logged(world: World, caplog: pytest.LogCaptureFixture) -> None:
    start(world)
    c = client()
    caplog.clear()
    assert shown(c).state == "printing"
    lines = logged(caplog)
    assert "print.piece" in [message for message, _ in lines]
    assert "bracket" not in str(lines) and "Shed X1C" not in str(lines) and "Benchy" not in str(lines)


def test_bench_look_draws_no_print_and_names_the_tool_that_reads_the_printers(world: World) -> None:
    tools = BenchLookTools(HOME.id, ALANA.id, BENCH, 1, 1)
    got = asyncio.run(tools.call(ToolCall(str(uuid4()), "bench_look", {"piece_id": PIECE})))
    assert got.is_error and "printing_printers" in got.content and not got.images
