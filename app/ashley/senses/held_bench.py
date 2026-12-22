"""Which bench a call works, kept with it when it is held (`proposal_payloads.HeldCall.bench`) and asked again of the turn
that agrees (`ashley.tools.tools.Tools.bench`). Piece ids are per bench, so a held call that works one runs only there."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class OnBench:
    """The bench a call works: its `id`, and the `chat` whose bench it is, when it is a chat's. A call that makes a chat's
    first bench has the chat and no id; neither is a call that works a bench nobody can name."""

    id: int | None = None
    chat: int | None = None


UNKNOWN = OnBench()
"""What a call stored before its bench was kept has, whether it works one or not."""


def same(held: OnBench | None, now: OnBench | None) -> bool:
    """Whether a call held on `held` may run in a turn where it works `now` (None: no bench). A call held on a bench runs
    on that bench alone, one held in a chat with no bench yet on that chat's, and one of an unknown bench only where the
    call works none."""
    if now is None:
        return held is None or held == UNKNOWN
    if held is None:
        return False
    if held.id is not None:
        return held.id == now.id
    return held.chat is not None and held.chat == now.chat


def to_json(bench: OnBench | None) -> dict[str, Any] | None:
    return None if bench is None else {"id": bench.id, "chat": bench.chat}


def from_json(raw: Mapping[str, Any] | None) -> OnBench | None:
    if raw is None:
        return None
    return OnBench(None if raw["id"] is None else int(raw["id"]), None if raw["chat"] is None else int(raw["chat"]))
