"""Which test files each of CI's `tests` shards runs: dealt heaviest first to the lightest shard. Every file weighs the
same except the few long ones listed here, whose seconds are far from any other file's; file size, lines and test counts
predicted them no better than name order did. A new file needs no entry.

    python tools/ci_shards.py <shard> <shards>    print that shard's files, one a line, from app/"""
import sys
from fnmatch import fnmatch
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
PATTERNS = ("test_*.py", "*_test.py")    # pytest's default `python_files`
# Seconds of setup, call and teardown over one full run: only the files of 10 s and more.
SECONDS: dict[str, float] = {
    "tests/contract/test_contract_http.py": 76,
    "tests/workshop_blind/test_undo_walk_contract.py": 65,
    "tests/test_people_erase.py": 45,
    "tests/workshop_blind/test_service_contract.py": 41,
    "tests/workshop_blind/test_route_contract.py": 36,
    "tests/contract/test_contract_kiosk.py": 22,
    "tests/workshop_blind/test_filing_refusals.py": 22,
    "tests/connection_kinds_blind/test_ck_routes.py": 20,
    "tests/household_page_blind/test_hpb_validation.py": 17,
    "tests/test_herdr_http_bridge.py": 17,
    "tests/test_removal_reads.py": 15,
    "tests/bench_jobs_blind/test_bjb_c14_c15_runner.py": 15,
    "tests/test_voice_voices_blind.py": 15,
    "tests/contract/test_contract_migrate.py": 15,
    "tests/test_voice_run.py": 14,
    "tests/contract/test_contract_web_push.py": 14,
    "tests/contract/test_memory_contract.py": 14,
    "tests/test_chats_filing.py": 14,
    "tests/test_hp_people_routes.py": 12,
    "tests/files_blind/test_fb_routes.py": 12,
    "tests/answer_dropped_blind/test_answer_dropped_turns.py": 11,
    "tests/contract/test_af_discord_map.py": 11,
    "tests/test_time_gate.py": 11,
    "tests/bench_media_blind/test_bm_pieces.py": 10,
    "tests/contract/test_contract_lease_site.py": 10,
    "tests/test_claude_code_tools.py": 10,
    "tests/test_watches_postgres.py": 10,
    "tests/skills_blind/test_skb_routes.py": 10,
}
OTHER_S = 1.27    # the mean of every other file in that run


def test_files(root: Path = APP, patterns: tuple[str, ...] = PATTERNS) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in (root / "tests").rglob("*.py")
                  if any(fnmatch(p.name, pattern) for pattern in patterns))


def deal(files: list[str], shards: int) -> list[list[str]]:
    """Each shard's files in name order: pytest loses a directory's conftest fixtures when that directory's files are
    named apart from each other."""
    dealt: list[list[str]] = [[] for _ in range(shards)]
    load = [0.0] * shards
    for name in sorted(files, key=lambda f: (-SECONDS.get(f, OTHER_S), f)):
        lightest = load.index(min(load))
        dealt[lightest].append(name)
        load[lightest] += SECONDS.get(name, OTHER_S)
    return [sorted(names) for names in dealt]


if __name__ == "__main__":
    shard, shards = int(sys.argv[1]), int(sys.argv[2])
    print("\n".join(deal(test_files(), shards)[shard]))
