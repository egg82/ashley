"""Running what a person agreed to (`tools.outside`): each held call in order through the turn's source with its stored
name and arguments under new call ids, and what she reads of it. Logs `outside.carried_out` with ids and counts, never
arguments, summaries or results."""

import logging
from collections.abc import Mapping
from dataclasses import dataclass

from .. import logs
from ..inference.model import ToolCall, ToolResult, ToolSpec
from ..senses import held_bench
from ..senses.proposal_payloads import HeldCall
from .outside_config import OutsideConfig
from .tools import Tools

log = logging.getLogger("ashley.tools")


def specs(config: OutsideConfig) -> tuple[ToolSpec, ...]:
    """`carry_out` and `decline`: the person's yes and no to what was held. Neither takes arguments, so neither can
    reach anything but the proposal the person was shown."""
    empty: dict[str, object] = {"type": "object", "properties": {}}
    return (ToolSpec("carry_out", config.carry_out_description, empty, outside=False, agrees=True),
            ToolSpec("decline", config.decline_description, empty, outside=False, agrees=True))


@dataclass(frozen=True)
class Ran:
    held: HeldCall
    spec: ToolSpec | None
    got: ToolResult | None


async def run_each(source: Tools, offered: Mapping[str, ToolSpec], call_id: str, held: tuple[HeldCall, ...],
                   turn: tuple[int, int] | None) -> list[Ran]:
    """Each held call run through `source` when it offers the tool now (`offered`) and works the bench it was held on
    (`held_bench.same`), else left not run."""
    done: list[Ran] = []
    for i, h in enumerate(held, 1):
        spec = offered.get(h.tool)
        call = ToolCall(f"{call_id}.{i}", h.tool, h.arguments)
        runs = spec is not None and held_bench.same(h.bench, await source.bench(call))
        got = await source.call(call) if runs else None
        done.append(Ran(h, spec, got))
    ran = sum(1 for r in done if r.got is not None)
    not_offered = sum(1 for r in done if r.spec is None)
    logs.info(log, "outside.carried_out", conversation=None if turn is None else turn[0],
              turn=None if turn is None else turn[1], calls=len(held), ran=ran, not_offered=not_offered,
              other_bench=len(held) - ran - not_offered)
    return done


def result(call_id: str, ran: list[Ran], config: OutsideConfig, private: bool = True) -> ToolResult:
    """What she reads of the calls that ran: one line each, its summary and what it returned; `outside` true when any
    result taints. Where the reply is not the person's alone (a shared device), each is its label and how it went, as
    a done receipt shows there, since she may say it aloud."""
    lines: list[str] = []
    tainting = False
    for i, r in enumerate(ran, 1):
        named = r.held.summary if private else r.held.label or config.unlabelled
        if r.got is None or r.spec is None:
            lines.append(f"{i}. {named}: {config.not_run}")
            continue
        tainting = tainting or (r.spec.outside if r.got.outside is None else r.got.outside)
        if not private:
            lines.append(f"{i}. {named}: {config.agreed_failed if r.got.is_error else config.agreed_ran}")
            continue
        lines.append(f"{i}. {named}: {'error: ' if r.got.is_error else ''}{r.got.content}")
    return ToolResult(call_id, "\n".join(lines), outside=tainting)
