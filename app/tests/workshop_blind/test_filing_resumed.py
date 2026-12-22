"""A turn of a chat whose runner dies and which another finishes from its checkpoint (`resume.sweep`), the chat filed
before, or while it was down. Pieces 1 to 3 are the project's own (`furnished_project`), so an id of the closed bench
names another piece there."""

import json
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from itertools import pairwise

import psycopg
import pytest
from ashley import services
from ashley.channels import resume
from ashley.channels.checkpoint import Checkpoint, loads
from ashley.conversations.inflight import Claim, InFlight
from ashley.conversations.postgres_inflight import PostgresInFlight
from ashley.db.database import Database
from ashley.inference.inference import Inference
from ashley.inference.model import ToolCalls
from contract.conversations_support import POLICY, db_url as db_url, migrated_template as migrated_template
from contract.inflight_outage_support import Outage
from fastapi.testclient import TestClient
from filing_support import box as box, chat_of, detail, file, furnished_project, make, new_chat, settled, titles
from respond_support import ALANA, wired as wired
from test_chat_own_pieces import Box
from test_filing_midturn import Interrupted, adds, called, loose

COPIED = 6
"""The id the one piece of a chat with no bench at first takes in the project: its log holds five commands."""


@dataclass
class Dying(Outage):
    """The real store until it has saved a checkpoint `last` is true of; then unreachable, so that is what the next
    runner finds. `saved` is each checkpoint it took."""

    last: Callable[[Checkpoint], bool] = lambda c: False
    saved: list[Checkpoint] = field(default_factory=list[Checkpoint])

    async def save(self, claim: Claim, checkpoint: str) -> None:
        await super().save(claim, checkpoint)
        self.saved.append(loads(checkpoint))
        self.down = self.last(self.saved[-1])


def ran(call_id: str) -> Callable[[Checkpoint], bool]:
    return lambda c: call_id in c.progress.done


def asked(call_id: str) -> Callable[[Checkpoint], bool]:
    return lambda c: c.progress.asked is not None and call_id in [a.id for a in c.progress.asked.calls]


def died(client: TestClient, chat: int, last: Callable[[Checkpoint], bool], model: Interrupted) -> Dying:
    """Her turn in `chat`, its runner gone once it has saved what `last` is true of."""
    store = Dying(PostgresInFlight(services.get(Database), POLICY, 60.0), last=last)
    services.register(InFlight, store)
    services.register(Inference, model)
    client.post(f"/api/chats/{chat}/messages", json={"text": "go on"})
    assert store.down
    return store


def resumed(client: TestClient, db_url: str, store: Dying, *rounds: ToolCalls) -> list[tuple[str, str]]:
    """What each call of the turn came to once another runner went on with `rounds`."""
    store.down, store.last = False, lambda c: False
    with psycopg.connect(db_url) as conn:
        conn.execute("UPDATE turn_work SET claimed_until = clock_timestamp() - interval '1 second'")
    model = scripted(*rounds)
    services.register(Inference, model)
    assert client.portal is not None
    assert client.portal.call(resume.sweep) == 1
    assert model.script == []
    return model.results()


def scripted(*rounds: ToolCalls) -> Interrupted:
    return Interrupted(lambda: pytest.fail("nothing is filed here"), rounds, at=-1)


def stored_before(db_url: str) -> None:
    """The one checkpoint kept, as a runner before `Checkpoint.chat_bench` stored it."""
    with psycopg.connect(db_url) as conn:
        row = conn.execute("SELECT checkpoint FROM turn_work").fetchone()
        assert row is not None
        raw = json.loads(row[0])
        del raw["chat_bench"]
        assert conn.execute("UPDATE turn_work SET checkpoint = %s", (json.dumps(raw),)).rowcount == 1


@pytest.mark.parametrize("old", [False, True], ids=["now", "stored-before"])
def test_an_id_of_the_bench_her_add_made_is_held_back_after_the_filing(box: Box, db_url: str, old: bool) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat = new_chat(client)
    before = settled(detail(client, project).pieces)
    store = died(client, chat, ran("add-c-one"), scripted(ToolCalls((adds("c-one"),))))
    if old:
        stored_before(db_url)
    assert file(client, chat, project).status_code == 200

    got = resumed(client, db_url, store, ToolCalls((adds("c-two"), called("bench_remove", "old", piece_id=1))),
                  ToolCalls((called("bench_read"),)),
                  ToolCalls((called("bench_edit", piece_id=COPIED, base_version=1, title="c-1", body="new"),)))

    assert got == [("add-c-one", "ok"), ("add-c-two", "ok"), ("old", "filed"), ("bench_read", "ok"), ("bench_edit", "ok")]
    assert settled(detail(client, project).pieces)[:3] == before
    assert list(titles(client, project).values())[3:] == ["c-1", "c-two"]


def test_the_bench_is_kept_with_the_adds_result_and_by_no_save_of_its_own(box: Box, db_url: str) -> None:
    client = box(ALANA)
    chat = new_chat(client)
    store = died(client, chat, ran("add-c-one"), scripted(ToolCalls((adds("c-one"),))))

    assert store.saved[0].chat_bench is None
    assert store.saved[-1].chat_bench == chat_of(client, chat).bench_id is not None
    without = [replace(c, chat_bench=None) for c in store.saved]
    assert all(a != b for a, b in pairwise(without))


@pytest.mark.parametrize(("began", "copied"), [("no bench", COPIED), ("its own bench", COPIED + 1)])
def test_a_turn_that_had_read_the_project_goes_on_with_its_ids(box: Box, db_url: str, began: str, copied: int) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat = new_chat(client) if began == "no bench" else loose(client, db_url)[0]
    model = Interrupted(lambda: file(client, chat, project), (
        ToolCalls((adds("c-one"),)), ToolCalls((adds("c-two"),)), ToolCalls((called("bench_read"),)),
        ToolCalls((called("bench_remove", piece_id=copied),))), at=1)
    store = died(client, chat, asked("bench_remove"), model)

    got = resumed(client, db_url, store)

    assert got == [("add-c-one", "ok"), ("add-c-two", "ok"), ("bench_read", "ok"), ("bench_remove", "ok")]
    assert copied not in titles(client, project)


def test_a_change_asked_for_with_the_read_of_the_project_is_still_held_back(box: Box, db_url: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat = new_chat(client)
    before = settled(detail(client, project).pieces)
    model = Interrupted(lambda: file(client, chat, project), (
        ToolCalls((adds("c-one"),)), ToolCalls((adds("c-two"),)),
        ToolCalls((called("bench_read"), called("bench_remove", "old", piece_id=1)))), at=1)
    store = died(client, chat, ran("bench_read"), model)

    got = resumed(client, db_url, store)

    assert got == [("add-c-one", "ok"), ("add-c-two", "ok"), ("bench_read", "ok"), ("old", "filed")]
    assert settled(detail(client, project).pieces)[:3] == before


@pytest.mark.parametrize("old", [False, True], ids=["now", "stored-before"])
def test_a_chat_not_filed_goes_on_with_the_ids_of_its_own_bench(box: Box, db_url: str, old: bool) -> None:
    client = box(ALANA)
    chat = new_chat(client)
    store = died(client, chat, ran("add-c-one"), scripted(ToolCalls((adds("c-one"),))))
    if old:
        stored_before(db_url)

    got = resumed(client, db_url, store, ToolCalls((called("bench_remove", piece_id=1),)))

    assert got == [("add-c-one", "ok"), ("bench_remove", "ok")]
    bench = chat_of(client, chat).bench_id
    assert bench is not None
    assert titles(client, bench) == {}


def test_a_turn_stored_before_whose_chat_became_a_project_reads_it_before_an_id_works(box: Box, db_url: str) -> None:
    """Its ids are right, but nothing in the checkpoint tells that from a filing."""
    client = box(ALANA)
    chat = new_chat(client)
    store = died(client, chat, ran("add-c-one"), scripted(ToolCalls((adds("c-one"),))))
    stored_before(db_url)
    assert make(client, chat).status_code == 200

    got = resumed(client, db_url, store, ToolCalls((called("bench_remove", "early", piece_id=1),)),
                  ToolCalls((called("bench_read"),)), ToolCalls((called("bench_remove", piece_id=1),)))

    assert got == [("add-c-one", "ok"), ("early", "filed"), ("bench_read", "ok"), ("bench_remove", "ok")]


def test_an_add_made_again_in_the_project_does_not_make_the_old_ids_the_projects(box: Box, db_url: str) -> None:
    client = box(ALANA)
    project, _ = furnished_project(client, db_url)
    chat = new_chat(client)
    model = Interrupted(lambda: file(client, chat, project), (ToolCalls((adds("c-one"),)), ToolCalls((adds("c-two"),))),
                        at=1)
    store = died(client, chat, ran("add-c-two"), model)

    kept = store.saved[-1].chat_bench
    assert kept is not None and kept != project

    got = resumed(client, db_url, store, ToolCalls((called("bench_remove", "old", piece_id=1),)))
    assert got[-1] == ("old", "filed")
    assert list(titles(client, project).values())[:3] == ["p-roof", "p-floor", "p-door"]
