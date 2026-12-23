"""`GET /api/benches/{b}/jobs/{j}/screen` through the real app over a fake bridge: the screen of the session the
person's own Claude Code job runs in, on the job's machine; anyone else's job, another bench's, one with no session and
an ended one are the same 404 as none, and the bridge is not called; the screen never reaches the log."""

import logging
from collections.abc import Generator
from dataclasses import replace

import pytest
from ashley import services
from ashley.api.claude_screen import SessionScreen
from ashley.connections.connections import Connections
from ashley.errands.bench_jobs import BenchJobs, Job, State
from ashley.herdr.bridge import Bridge
from ashley.people.model import Person
from fastapi.testclient import TestClient
from respond_support import ALANA, SAM
from test_bench_jobs_route import Held, job
from test_claude_screen_route import ID, TEXT, ScreenBridge, client, listed

BENCH = 3
URL = f"/api/benches/{BENCH}/jobs/5/screen"


@pytest.fixture
def bridge() -> Generator[ScreenBridge]:
    yield ScreenBridge(listed=listed())
    services.unregister(Bridge)
    services.unregister(Connections)


@pytest.fixture
def jobs() -> Generator[Held]:
    yield Held({})
    services.unregister(BenchJobs)


def reader(bridge: ScreenBridge, jobs: Held, who: Person = ALANA, signed_in: bool = True) -> TestClient:
    c = client(bridge, who=who, signed_in=signed_in)
    services.register(BenchJobs, jobs)  # after the app, whose wiring registers its own
    return c


def running(state: State = "running", machine_id: int | None = None) -> Job:
    return replace(job(BENCH, ALANA.id, ALANA.household_id), worker="claude_code", session_id=ID, state=state,
                   machine_id=machine_id)


def screen(c: TestClient, url: str = URL) -> SessionScreen:
    got = c.get(url)
    assert got.status_code == 200, got.text
    return SessionScreen.model_validate(got.json())


def test_the_owner_reads_the_session_their_job_runs_in(bridge: ScreenBridge, jobs: Held) -> None:
    jobs.rows[5] = running()
    c = reader(bridge, jobs)
    got = screen(c)
    assert (got.state, got.status, got.text) == ("live", "working", TEXT)
    assert [(person, session) for person, session, _ in bridge.asked] == [(ALANA.id, ID)]
    assert screen(c, f"{URL}?seen={got.digest}").text is None


@pytest.mark.parametrize(("who", "row", "url"), [
    (SAM, running(), URL),
    (ALANA, running(), f"/api/benches/{BENCH + 1}/jobs/5/screen"),
    (ALANA, running(), f"/api/benches/{BENCH}/jobs/6/screen"),
    (ALANA, running(state="done"), URL),
    (ALANA, replace(running(), session_id=None), URL),
], ids=["another person", "another bench", "no such job", "ended", "no session"])
def test_no_job_of_theirs_to_show_is_one_404_and_the_bridge_is_not_asked(bridge: ScreenBridge, jobs: Held,
                                                                       who: Person, row: Job, url: str) -> None:
    jobs.rows[5] = row
    got = reader(bridge, jobs, who).get(url)
    assert (got.status_code, got.json()) == (404, {"code": "not_found", "detail": "no such bench"})
    assert bridge.asked == []


def test_a_job_on_a_machine_no_longer_held_says_so_and_no_other_machine_is_read(bridge: ScreenBridge, jobs: Held) -> None:
    jobs.rows[5] = running(machine_id=999)
    assert screen(reader(bridge, jobs)).state == "unknown_machine" and bridge.asked == []


@pytest.mark.parametrize(("attr", "value", "state"), [
    ("listed", {}, "gone"),
    ("read_refuse", "herdr_unavailable", "unreachable"),
])
def test_a_session_gone_and_a_machine_that_cannot_be_reached_differ(bridge: ScreenBridge, jobs: Held, attr: str,
                                                                    value: object, state: str) -> None:
    jobs.rows[5] = running()
    setattr(bridge, attr, value)
    assert screen(reader(bridge, jobs)).state == state


def test_an_unreachable_store_is_503_and_no_sign_in_401(bridge: ScreenBridge, jobs: Held) -> None:
    jobs.rows[5] = running()
    assert reader(bridge, jobs, signed_in=False).get(URL).status_code == 401
    jobs.down = True
    assert reader(bridge, jobs).get(URL).status_code == 503
    assert bridge.asked == []


def test_the_screen_never_reaches_the_log(bridge: ScreenBridge, jobs: Held, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    jobs.rows[5] = running()
    screen(reader(bridge, jobs))
    assert not any("SECRET-SCREEN-WORDS" in (r.getMessage() + str(getattr(r, "fields", ""))) for r in caplog.records)
