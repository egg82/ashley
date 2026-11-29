"""The electronics method teaches the circuit helper and kind by name: what the seed calls on `ashley_circuit` is
defined in the helper, the `circuit` kind it names is code in the `circuit` language, and the bench guidance sends a
circuit there."""

import ast
import re
from pathlib import Path

import pytest
from ashley.skills import config as skills_config
from ashley.skills import seeds
from ashley.tools.bench_specs import INSTRUCTIONS
from ashley.workshop import rules

ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / "deploy" / "circuit" / "ashley_circuit.py"


def called(text: str) -> set[str]:
    return set(re.findall(r"\bac\.(\w+)\(", text))


def defined(source: str) -> set[str]:
    return {n.name for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)}


@pytest.mark.xfail(strict=True, reason="no electronics method yet")
def test_every_helper_the_method_calls_exists() -> None:
    body = seeds.load(skills_config.load())["electronics"].body
    assert "import ashley_circuit as ac" in body
    assert {"finish", "spice"} <= called(body) <= defined(HELPER.read_text())


def test_the_name_finder_sees_a_missing_helper() -> None:
    assert called("ac.finish(); ac.ghost(1)") - defined("def finish(): pass") == {"ghost"}


@pytest.mark.xfail(strict=True, reason="no electronics method yet")
def test_the_method_and_the_bench_guidance_name_the_circuit_kind() -> None:
    body = seeds.load(skills_config.load())["electronics"].body
    assert rules.load().kinds["circuit"].language == "circuit"
    assert "kind `circuit`" in body and "bench_run" in body
    assert "kind circuit" in INSTRUCTIONS and "kind of work to electronics" in INSTRUCTIONS
