"""A person's benches and one of the household's, each with a row in every table that names a bench: rows for the erasure's
tests, each marked with what erasing the person does to it."""

import json
from dataclasses import dataclass

from people_erase_rows_support import Row, Seeds

THEN = "2026-01-01T00:00Z"
RAN = {"language": "python", "script": "s", "stdin": "", "files": "{}"}
OF_BENCH = ("benches", "bench_commands", "bench_installs", "bench_pieces", "bench_links", "bench_saves", "bench_reactions",
            "bench_findings", "bench_site_frames", "bench_tidy", "automation_shadows", "automation_shadow_firings")
"""The tables whose rows are on a bench and hang on nothing else."""


@dataclass(frozen=True)
class Benches:
    own: int
    house: int


def benches(seeds: Seeds, household: int, person: int, device: int) -> Benches:
    """Two of theirs, a closed one with nothing on it but a piece, and the household's, which keeps what they did on it and
    has a shadow run still going."""
    own = seeds.put("benches", person, household_id=household, owner_id=person, title="t")["id"]
    closed = seeds.put("benches", person, household_id=household, owner_id=person, title="t", closed_at=THEN)["id"]
    seeds.put("bench_pieces", person, household_id=household, bench_id=closed, piece_id=1, kind="note", title="t", body="b",
              version=1, place_order=1, changed_by=1)
    house = seeds.put("benches", household_id=household, device_id=device, title="house")["id"]
    _filled(seeds, household, person, own, person, ended=True)
    _filled(seeds, household, person, house, None, ended=False)
    return Benches(own, house)


def _filled(seeds: Seeds, household: int, person: int, bench: int, goes: int | None, ended: bool) -> None:
    on = {"household_id": household, "bench_id": bench}
    for seq in (1, 2):
        seeds.put("bench_commands", goes, **on, seq=seq, person_id=person, command="{}", outcome="accepted", effect="{}")
    seeds.put("bench_installs", goes, **on, seq=1, piece_id=1, action="install", automation_id=f"a{bench}",
              before=json.dumps({"config": None}), touched=True, wake_events=["door"], shadow=False)
    for piece in (1, 2):
        seeds.put("bench_pieces", goes, **on, piece_id=piece, kind="note", title="t", body="b", version=1, place_order=piece,
                  changed_by=1)
    seeds.put("bench_links", goes, **on, from_piece=1, kind="supports", to_piece=2, seq=1)
    seeds.put("bench_saves", goes, **on, piece_id=1, seq=1)
    seeds.put("bench_reactions", goes, **on, to_seq=1)
    seeds.put("bench_findings", goes, **on, piece_id=1, kind="debris", quote="q", why="w")
    seeds.put("bench_site_frames", goes, **on, url="https://site.test", title="t")
    seeds.put("bench_tidy", goes, **on, versions="{}")
    seeds.put("automation_shadows", goes, **on, install_seq=1, piece_id=1, version=1, person_id=person, started_at=THEN,
              ends_at="2026-01-02T00:00Z", ended_at="2026-01-02T00:00Z" if ended else None)
    seeds.put("automation_shadow_firings", goes, **on, install_seq=1, kind="would", fired_at=THEN, context="c")
    skill = {**on, "family": "skill", "kind": f"on{bench}", "version": 1, "body": "b", "what": "w", "why": "w",
             "status": "live", "base_version": 0, "person_id": person}
    if goes is None:
        seeds.put("skill_versions", None, **skill)
    else:
        seeds.put_emptied("skill_versions", goes, ("bench_id",), **skill)


def made(seeds: Seeds, household: int, person: int, said: Row, shared: Row, on: Benches) -> None:
    """Code runs and looks asked for in a turn that goes and in one that stays, off any bench and on each. A look is shown
    under its turn, and a run on a bench by whoever has the bench."""
    def asked(turn: Row, call: str) -> dict[str, object]:
        return {"household_id": household, "conversation_id": turn["conversation_id"], "turn_id": turn["id"], "call_id": call}
    look = {"sha256": "a" * 64, "media_type": "image/png", "size": 1}
    for seq, (turn, goes) in enumerate(((said, person), (shared, None)), start=1):
        placed = {"bench_seq": seq, "piece_id": 1, "piece_version": 1}
        seeds.put("code_runs", goes, **asked(turn, "loose"), **RAN)
        seeds.put("code_runs", person, **asked(turn, "own"), **RAN, **placed, bench_id=on.own)
        if goes is None:
            seeds.put("code_runs", **asked(turn, "house"), **RAN, **placed, bench_id=on.house)
        else:
            seeds.put_emptied("code_runs", goes, ("conversation_id", "turn_id", "call_id"), **asked(turn, "house"), **RAN,
                              **placed, bench_id=on.house)
        seeds.put("bench_looks", goes, **asked(turn, "loose"), **look)
        seeds.put("bench_looks", goes, **asked(turn, "own"), **look, bench_id=on.own, piece_id=1)
