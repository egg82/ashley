"""What a check of an open-ended errand asked its person's OK for (`wakes.asked`, `Check.asked`): the held proposal's id,
the tools whose calls it holds, and the answer. Written by `ashley.senses.postgres_proposals` in the transactions that
store and take the proposal, so the checks that follow know it after the proposal itself is gone. Never a call's
arguments or summary, which may be outside words."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

Answer = Literal["agreed", "declined"]


@dataclass(frozen=True)
class Asked:
    """`answer` is None while no answer is recorded: it waits, it lapsed, a later proposal replaced it, or a release
    that kept no answer took it."""

    proposal: int
    tools: tuple[str, ...]
    answer: Answer | None = None


def to_json(proposal: int, tools: Iterable[str]) -> dict[str, Any]:
    return {"proposal": proposal, "tools": sorted(set(tools))}


def from_json(raw: Mapping[str, Any] | None) -> Asked | None:
    if raw is None:
        return None
    answer = raw.get("answer")
    return Asked(int(raw["proposal"]), tuple(str(t) for t in raw["tools"]),
                 answer if answer in ("agreed", "declined") else None)
