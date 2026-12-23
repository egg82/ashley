"""CI's shards (tools/ci_shards.py): together they run every file pytest collects, each in one shard."""
from collections import Counter
from pathlib import Path

import pytest

from tools import ci_shards

SHARDS = 8    # ci.yml's SHARDS


def faults(dealt: list[list[str]], collected: list[str]) -> list[str]:
    runs = Counter(name for shard in dealt for name in shard)
    return sorted(f"{name}: run {runs[name]} times, collected {int(name in collected)}"
                  for name in {*runs, *collected} if runs[name] != 1 or name not in collected)


def test_every_collected_file_is_in_exactly_one_shard(pytestconfig: pytest.Config) -> None:
    assert pytestconfig.getini("testpaths") == ["tests"]
    collected = ci_shards.test_files(patterns=tuple(pytestconfig.getini("python_files")))
    assert Path(__file__).relative_to(ci_shards.APP).as_posix() in collected
    dealt = ci_shards.deal(ci_shards.test_files(), SHARDS)
    assert all(dealt) and faults(dealt, collected) == []
    assert all(shard == sorted(shard) for shard in dealt)


@pytest.mark.parametrize("dealt", [[["a"], []], [["a", "b"], ["b"]], [["a"], ["b", "c"]]], ids=["dropped", "twice", "extra"])
def test_the_partition_check_finds_a_bad_deal(dealt: list[list[str]]) -> None:
    assert faults(dealt, ["a", "b"])


def test_both_of_pytests_name_shapes_are_found_at_any_depth(tmp_path: Path) -> None:
    for name in ("tests/test_a.py", "tests/deep/er/b_test.py", "tests/deep/support.py", "tests/conftest.py"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).touch()
    assert ci_shards.test_files(tmp_path) == ["tests/deep/er/b_test.py", "tests/test_a.py"]


def test_a_long_file_is_dealt_first_and_the_others_fill_around_it() -> None:
    long = max(ci_shards.SECONDS, key=lambda name: ci_shards.SECONDS[name])
    short = [f"tests/a/test_{i}.py" for i in range(100)]    # all before it in name order
    dealt = ci_shards.deal([*short, long], 2)
    loads = [sum(ci_shards.SECONDS.get(name, ci_shards.OTHER_S) for name in shard) for shard in dealt]
    assert abs(loads[0] - loads[1]) <= ci_shards.OTHER_S


def test_every_weighted_file_exists() -> None:
    # A renamed long file would be dealt as a short one.
    assert set(ci_shards.SECONDS) <= set(ci_shards.test_files())
