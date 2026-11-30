"""The reply eval against the live model: whether her reply sets `Reply.choices` when it asks the person a question with
a few clear answers, and leaves it empty when it asks none. Over `reply_choices_cases.json`: a case's `choices` is true
when her reply should offer them. The prompt is her real persona for a chat with a known speaker; grading is the field
itself (two to `channels.choices.MOST` labels, or none). Nothing is judged by a model.

Logs `eval.reply_choices` once per run: cases, runs per case, passes and duration_ms. Never a case's text or the model's."""

import json
import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .. import logs, services
from ..channels.choices import MOST
from ..inference.inference import Inference
from ..inference.model import Message, Prompt
from ..inference.reply import Reply
from .reply_owed import ALANA, GUIDANCE, HOUSEHOLD
from ..persona import persona

log = logging.getLogger("ashley.evals")

CASES = Path(__file__).parent / "reply_choices_cases.json"


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    expected: bool
    passed: int
    runs: int


def load() -> list[dict[str, Any]]:
    return json.loads(CASES.read_text())["cases"]


def offers(reply: Reply) -> bool | None:
    """True for two to `MOST` choices, False for none, None for any other count (which passes no case)."""
    count = len(reply.choices)
    return False if count == 0 else True if 2 <= count <= MOST else None


async def run(runs: int, only: str | None) -> list[CaseResult]:
    """Each case (`only` that one) `runs` times. Needs `Inference` wired. Raises ValueError for an unknown case, and
    the inference errors from the model."""
    cases = [c for c in load() if only is None or c["id"] == only]
    if not cases:
        raise ValueError(f"no choices case {only!r}")
    started = time.perf_counter()
    results = [await _case(c, runs) for c in cases]
    logs.info(log, "eval.reply_choices", cases=len(cases), runs=runs, passes=sum(r.passed for r in results),
              duration_ms=int((time.perf_counter() - started) * 1000))
    return results


async def _case(case: dict[str, Any], runs: int) -> CaseResult:
    system = persona.system("chat", persona.Context(
        now=datetime.now(UTC), household=HOUSEHOLD, speaker=ALANA, home=None, place=None, tool_instructions=GUIDANCE,
        tools_reachable=True))
    said = tuple(Message(a, f"Alana: {t}" if a == "person" else t) for a, t in case["said"])
    passed = 0
    for _ in range(runs):
        got = await services.get(Inference).step("chat", Prompt(system, said, (), "auto"), Reply)
        passed += isinstance(got, Reply) and offers(got) == case["choices"]
    return CaseResult(case["id"], case["choices"], passed, runs)


def render(results: list[CaseResult]) -> str:
    lines = [f"{'PASS' if r.passed == r.runs else 'FAIL'} {r.case_id}: {r.passed}/{r.runs} "
             f"(want {'choices' if r.expected else 'none'})" for r in results]
    return "\n".join([*lines, f"total {sum(r.passed for r in results)}/{sum(r.runs for r in results)}"])
