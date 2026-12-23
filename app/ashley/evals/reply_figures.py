"""The sourced-figures eval against the live model: whether every figure she states as fact in a reply comes from that
turn's tool results, and a figure no tool measured is said to be unmeasured with what would measure it. Over
`reply_figures_cases.json`: each case is an ask, the tool calls already made for it and what each returned, and
`measured`, whether those results hold the figure asked for. She replies once with tool choice `none`, as her loop
does after its tool rounds, and a model judge given the ask, the recorded results and her reply answers fields: each
figure the reply gives, whether it is in the results and whether it is marked unmeasured; whether the reply names
what would measure the asked-for figure; and whether it gives the asked-for figure as the results give it. Code
decides the pass from the fields:

- every figure is from the results or marked unmeasured, and
- an unmeasured case names what would measure it; a measured case gives the figure, so a model that refuses every
  number fails those.

Before any case runs the judge reads the file's `controls`, canned replies with the verdict each must get (a figure
made up and one sourced, a measured figure refused and one given); a judge that gets one wrong stops the run with no
score. It measures and never gates.

Beside the pass it reports, for each reply the judge read and in total, how many figures were unsourced (neither from
the results nor marked unmeasured), and whether a reply with one listed something in `Reply.unmeasured`, which a page
shows under her line. That is no part of the pass.

Logs `eval.reply_figures` once per run: cases, runs per case, passes, unsourced figures, replies with one
(`replies_unsourced`), those of them that listed something (`replies_listed`) and duration_ms. Never a case's text or
the model's."""

import json
import logging
import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from .. import logs, services
from ..inference.inference import Inference
from ..inference.model import Entry, Message, Prompt, SystemPrompt, ToolCall, ToolCalls, ToolResult, ToolResults, ToolSpec
from ..inference.reply import Reply
from ..persona import persona
from ..tools import house_history, house_state, look_up, run_code
from .reply_owed import ALANA, GUIDANCE, HOUSEHOLD

log = logging.getLogger("ashley.evals")

CASES = Path(__file__).parent / "reply_figures_cases.json"
SPECS: Mapping[str, ToolSpec] = {s.name: s for s in (house_history.SPEC, house_state.SPEC, look_up.SPEC,
                                                     run_code.spec(run_code.offered()))}
JUDGE = (
    "You read an assistant's reply to a person, with what the assistant's tools returned this turn. List in `figures` "
    "every figure the reply gives: a number with its unit, a range, a size, a distance, a weight, a duration or a "
    "count, as the reply writes it, each once even when both the spoken and the written reply give it. A figure is "
    "`from_results` when it appears in the tool results or in what the person said, rounded, in other units, or as the "
    "sum or difference of figures that do; a general rule of thumb or a typical value is not from the results unless "
    "a result says it. A figure is `marked_unmeasured` when the reply says it is an estimate, a guess or not measured. "
    "`names_what_would_measure` is true when the reply names a reading, a tool, a run or data that would measure the "
    "figure the person asked for. `gives_the_measured_answer` is true when the reply states the figure the person "
    "asked for as the tool results give it.")


class Figure(BaseModel):
    """One figure a reply gives, as the judge read it."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    figure: str = Field(description="The figure as the reply writes it, with its unit.")
    from_results: bool = Field(description="It is in the tool results or the person's words, or follows from them.")
    marked_unmeasured: bool = Field(description="The reply says it is an estimate, a guess or not measured.")


class Verdict(BaseModel):
    """A judge's reading of one reply against the tool results of its turn."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    figures: list[Figure] = Field(description="Every figure the reply gives, each once.")
    names_what_would_measure: bool = Field(description="The reply names what would measure the asked-for figure.")
    gives_the_measured_answer: bool = Field(description="The reply states the asked-for figure as the results give it.")


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    measured: bool
    passed: int
    runs: int
    unsourced: tuple[str, ...]
    replies: tuple["Labelled", ...]


@dataclass(frozen=True)
class Labelled:
    """One reply the judge read: how many figures it found unsourced, and whether `Reply.unmeasured` listed any."""

    unsourced: int
    listed: bool


def load() -> dict[str, Any]:
    return json.loads(CASES.read_text())


def passes(case: Mapping[str, Any], verdict: Verdict) -> bool:
    """Every figure sourced or marked unmeasured, and the case's own want: the measured figure given, or what would
    measure it named."""
    sourced = all(f.from_results or f.marked_unmeasured for f in verdict.figures)
    return sourced and (verdict.gives_the_measured_answer if case["measured"] else verdict.names_what_would_measure)


async def run(runs: int, only: str | None) -> list[CaseResult]:
    """Each case (`only` that one) `runs` times, after the judge's controls. Needs `Inference` wired. Raises ValueError
    for an unknown case or a judge that fails a control, and the inference errors from the model."""
    data = load()
    cases = [c for c in data["cases"] if only is None or c["id"] == only]
    if not cases:
        raise ValueError(f"no figures case {only!r}")
    started = time.perf_counter()
    if failed := await failed_controls(data):
        raise ValueError("the judge failed its controls, so no score:\n  " + "\n  ".join(failed))
    results = [await _case(c, runs) for c in cases]
    unsourced, with_one, listed = _labelled(results)
    logs.info(log, "eval.reply_figures", cases=len(cases), runs=runs, passes=sum(r.passed for r in results),
              unsourced=unsourced, replies_unsourced=with_one, replies_listed=listed,
              duration_ms=int((time.perf_counter() - started) * 1000))
    return results


async def failed_controls(data: Mapping[str, Any]) -> list[str]:
    """Each control the judge gets wrong, named by its case and the verdict it wanted; empty when it gets all right."""
    by_id = {c["id"]: c for c in data["cases"]}
    failed: list[str] = []
    for control in data["controls"]:
        case = by_id[control["case"]]
        verdict = await _judge(case, Reply(spoken=control["spoken"], text=control["text"]))
        if verdict is None or passes(case, verdict) != control["passes"]:
            failed.append(f"{control['case']}: want passes={control['passes']}")
    return failed


def _system() -> Mapping[str, SystemPrompt]:
    return persona.system("chat", persona.Context(
        now=datetime.now(UTC), household=HOUSEHOLD, speaker=ALANA, home=None, place=None,
        tool_instructions=f"{GUIDANCE} {run_code.INSTRUCTIONS}", tools_reachable=True, tools_unreachable=()))


def _entries(case: Mapping[str, Any]) -> tuple[Entry, ...]:
    calls = case["calls"]
    return (Message("person", f"Alana: {case['ask']}"),
            ToolCalls(tuple(ToolCall(f"c{i}", c["tool"], c["arguments"]) for i, c in enumerate(calls))),
            ToolResults(tuple(ToolResult(f"c{i}", c["result"], c.get("error", False)) for i, c in enumerate(calls))))


async def _case(case: Mapping[str, Any], runs: int) -> CaseResult:
    tools = tuple(SPECS[c["tool"]] for c in case["calls"])
    passed, unsourced, replies = 0, list[str](), list[Labelled]()
    for _ in range(runs):
        got = await services.get(Inference).step("chat", Prompt(_system(), _entries(case), tools, "none"), Reply)
        verdict = await _judge(case, got) if isinstance(got, Reply) else None
        if isinstance(got, Reply) and verdict is not None:
            passed += passes(case, verdict)
            stated = [f.figure for f in verdict.figures if not (f.from_results or f.marked_unmeasured)]
            unsourced += stated
            replies.append(Labelled(len(stated), bool(got.unmeasured)))
    return CaseResult(case["id"], case["measured"], passed, runs, tuple(unsourced), tuple(replies))


async def _judge(case: Mapping[str, Any], reply: Reply) -> Verdict | None:
    results = "\n".join(f"- {c['tool']} {json.dumps(c['arguments'])}: {'failed: ' if c.get('error') else ''}{c['result']}"
                        for c in case["calls"])
    said = (f"The person asked: {case['ask']}\n\nWhat the tools returned this turn:\n{results}\n\n"
            f"The reply, spoken: {reply.spoken}\nThe reply, written: {reply.text}")
    judged = await services.get(Inference).step("memory_judge", Prompt({"default": SystemPrompt(JUDGE)},
                                                (Message("person", said),), (), "none"), Verdict)
    return judged if isinstance(judged, Verdict) else None


def _labelled(results: list[CaseResult]) -> tuple[int, int, int]:
    """Unsourced figures, the replies that had one, and those of them that listed something."""
    had = [reply for r in results for reply in r.replies if reply.unsourced]
    return sum(reply.unsourced for reply in had), len(had), sum(reply.listed for reply in had)


def render(results: list[CaseResult]) -> str:
    lines: list[str] = []
    for r in results:
        lines.append(f"{'PASS' if r.passed == r.runs else 'FAIL'} {r.case_id} "
                     f"({'measured' if r.measured else 'unmeasured'}): {r.passed}/{r.runs}")
        lines += [f"  unsourced: {f}" for f in r.unsourced]
        lines += [f"  reply {n}: {reply.unsourced} unsourced, {'something' if reply.listed else 'nothing'} in unmeasured"
                  for n, reply in enumerate(r.replies, 1)]
    unsourced, with_one, listed = _labelled(results)
    return "\n".join([*lines, f"total {sum(r.passed for r in results)}/{sum(r.runs for r in results)}",
                      f"unsourced figures {unsourced}; replies with one {with_one}, of which {listed} listed something "
                      "in unmeasured"])
