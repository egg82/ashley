"""Whether nobody asked for what a proposal of hers would do (`Proposal.unasked`): what code knows of the turn or the
call, else the `unasked` argument she fills where she makes it, else None, which is unknown and never "asked"."""

from collections.abc import Mapping
from typing import Any

ARGUMENT = "unasked"
PROPERTY: dict[str, object] = {"type": "boolean", "description": "true if they did not ask for this"}
_TAKERS = ("remind", "change_reminder", "remind_on_money", "watch", "house_change")


def of(arguments: Mapping[str, object], known: bool | None) -> bool | None:
    """`known` when code knows, else the argument when she gave a boolean."""
    if known is not None:
        return known
    given = arguments.get(ARGUMENT)
    return given if isinstance(given, bool) else None


def without(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """`arguments` of the tool `name` as a held call keeps and shows them: without `unasked`, where it is that
    argument."""
    return {k: v for k, v in arguments.items() if k != ARGUMENT} if name in _TAKERS else arguments
