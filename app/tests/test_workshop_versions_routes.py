"""Version numbers through the real app over a real database: each piece of a bench's read carries its place in its
`version_of` chain and the piece it was made from, worked out on read, so a chain keeps its numbers when an older
version leaves the layout and a branch numbers each end from the same root."""

from fastapi.testclient import TestClient

from ashley.api.workshop_models import BenchDetail
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from respond_support import ALANA, Fakes, wired as wired
from test_workshop_routes import ADD, As, command, opened
from test_workshop_routes import signed_in as signed_in


def _versions(alana: TestClient, bench_id: int) -> dict[int, tuple[int, int | None]]:
    detail = BenchDetail.model_validate(alana.get(f"/api/benches/{bench_id}").json())
    return {p.id: (p.version_number, p.version_of) for p in (*detail.pieces, *detail.shelf)}


def test_a_chain_numbers_each_version_from_its_root_and_keeps_them_when_one_is_shelved(
        signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    bench = opened(alana)
    for title in ("v1", "v2", "v3", "alone"):
        command(alana, bench.id, {**ADD, "title": title})
    command(alana, bench.id, {"type": "link", "from_id": 2, "kind": "version_of", "to_id": 1})
    command(alana, bench.id, {"type": "link", "from_id": 3, "kind": "version_of", "to_id": 2})
    assert _versions(alana, bench.id) == {1: (1, None), 2: (2, 1), 3: (3, 2), 4: (1, None)}
    command(alana, bench.id, {"type": "archive", "piece_id": 2})
    assert _versions(alana, bench.id) == {1: (1, None), 2: (2, 1), 3: (3, 2), 4: (1, None)}


def test_a_branch_numbers_both_ends_from_the_same_root_and_another_kind_of_link_is_no_version(
        signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    bench = opened(alana)
    for title in ("root", "left", "right", "next"):
        command(alana, bench.id, {**ADD, "title": title})
    command(alana, bench.id, {"type": "link", "from_id": 2, "kind": "version_of", "to_id": 1})
    command(alana, bench.id, {"type": "link", "from_id": 3, "kind": "version_of", "to_id": 1})
    command(alana, bench.id, {"type": "link", "from_id": 4, "kind": "depends_on", "to_id": 3})
    assert _versions(alana, bench.id) == {1: (1, None), 2: (2, 1), 3: (2, 1), 4: (1, None)}


def test_a_new_version_is_added_and_linked_to_the_old_which_stays_as_it_was(signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    bench = opened(alana)
    command(alana, bench.id, {**ADD, "title": "v1", "body": "M3 screws"})
    made = alana.post(f"/api/benches/{bench.id}/pieces/1/versions", json={"title": "v2", "body": "M4 screws"})
    assert (made.status_code, made.json()) == (200, {"seq": 3, "piece_id": 2})
    detail = BenchDetail.model_validate(alana.get(f"/api/benches/{bench.id}").json())
    pieces = {p.id: (p.kind, p.title, p.body, p.piece_version, p.version_number, p.version_of) for p in detail.pieces}
    assert pieces == {1: ("note", "v1", "M3 screws", 1, 1, None), 2: ("note", "v2", "M4 screws", 1, 2, 1)}
    assert [(r.type, r.author, r.piece_id) for r in detail.recent] == [
        ("add", "person", 1), ("add", "person", 2), ("link", "person", 2)]


def test_a_version_of_a_piece_off_the_layout_or_with_a_turn_not_theirs_is_refused_and_adds_nothing(
        signed_in: As, wired: Fakes) -> None:
    alana = signed_in(ALANA)
    bench = opened(alana)
    command(alana, bench.id, ADD)
    command(alana, bench.id, {"type": "archive", "piece_id": 1})
    for path, params in ((f"/api/benches/{bench.id}/pieces/1/versions", {}),
                         (f"/api/benches/{bench.id}/pieces/9/versions", {}),
                         (f"/api/benches/{bench.id}/pieces/1/versions", {"turn_id": 999999})):
        refused = alana.post(path, json={"title": "v2", "body": ""}, params=params)
        assert (refused.status_code, refused.json()["code"]) == (422, "refused")
    assert alana.post(f"/api/benches/{bench.id + 99}/pieces/1/versions", json={"title": "v2", "body": ""}).status_code == 404
    assert BenchDetail.model_validate(alana.get(f"/api/benches/{bench.id}").json()).pieces == []
