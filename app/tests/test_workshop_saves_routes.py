"""Saves through the real app over a real database: a save and an unsave arriving as the person's commands, the bench's
read carrying its saved pieces with the newest version of each, each refusal a 409 with its reason, and `/api/saved`
listing the person's own saves only, a page at a time."""

from ashley.api.bench_saved_models import SavedList
from ashley.api.workshop_models import BenchDetail
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from respond_support import ALANA, SAM, Fakes, wired as wired
from test_workshop_routes import ADD, As, command, opened
from test_workshop_routes import signed_in as signed_in


def test_a_save_and_an_unsave_arrive_as_the_persons_commands_and_the_read_carries_the_newest_version(
        signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    bench = opened(alana)
    for title in ("v1", "v2"):
        command(alana, bench.id, {**ADD, "title": title})
    assert command(alana, bench.id, {"type": "save", "piece_id": 1}) == (200, {"seq": 3, "piece_id": 1})
    command(alana, bench.id, {"type": "link", "from_id": 2, "kind": "version_of", "to_id": 1})
    detail = BenchDetail.model_validate(alana.get(f"/api/benches/{bench.id}").json())
    assert [(s.piece_id, s.newest_id) for s in detail.saved] == [(1, 2)]
    assert [(r.type, r.piece_id, r.author) for r in detail.recent if r.type == "save"] == [("save", 1, "person")]
    assert command(alana, bench.id, {"type": "unsave", "piece_id": 1}) == (200, {"seq": 5, "piece_id": 1})
    assert BenchDetail.model_validate(alana.get(f"/api/benches/{bench.id}").json()).saved == []


def test_each_save_refusal_is_409_with_its_reason(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    bench = opened(alana)
    command(alana, bench.id, ADD)
    command(alana, bench.id, ADD)
    command(alana, bench.id, {"type": "save", "piece_id": 1})
    command(alana, bench.id, {"type": "archive", "piece_id": 2})
    for body, why in [({"type": "save", "piece_id": 9}, "no_such_piece"), ({"type": "save", "piece_id": 2}, "no_such_piece"),
                      ({"type": "save", "piece_id": 1}, "already_saved"), ({"type": "unsave", "piece_id": 2}, "not_saved")]:
        status, raw = command(alana, bench.id, body)
        assert (status, raw["reason"]) == (409, why)
    assert command(alana, bench.id, {"type": "save", "piece_id": 1, "extra": 1})[0] == 422


def test_the_saved_list_is_the_persons_own_newest_first_a_page_at_a_time(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    one, two = opened(alana, "one"), opened(alana, "two")
    for bench in (one, two):
        command(alana, bench.id, ADD)
        command(alana, bench.id, {"type": "save", "piece_id": 1})
    sam = signed_in(SAM)
    theirs = opened(sam, "sam's")
    command(sam, theirs.id, ADD)
    command(sam, theirs.id, {"type": "save", "piece_id": 1})
    alana = signed_in(ALANA)
    first = SavedList.model_validate(alana.get("/api/saved", params={"limit": 1}).json())
    assert [s.bench_id for s in first.saved] == [two.id] and first.next_before is not None
    rest = SavedList.model_validate(alana.get("/api/saved", params={"limit": 1, "before": first.next_before}).json())
    assert [s.bench_id for s in rest.saved] == [one.id] and rest.next_before is None
    assert SavedList.model_validate(alana.get("/api/saved", params={"bench_id": theirs.id}).json()).saved == []
    assert alana.get("/api/saved", params={"limit": 0}).status_code == 422
