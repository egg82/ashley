"""The arguments she fills beside the ones a proposal of hers is made with: `unasked` (`Proposal.unasked`) and the names
of its buttons, `yes_label` and `no_label`. `unasked` is what code knows of the turn or the call, else her argument,
else None, which is unknown and never "asked". A label is kept only as printable text within `LABEL_CHARS`
(`proposal_args.json`) from a turn that has read no outside words; otherwise None, and the button says what it always
did. Nothing keys on a label."""

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..senses.proposal_payloads import HeldCalls, Payload
from ..senses.proposals import Proposal
from . import tainted

LABEL_CHARS: int = json.loads(Path(__file__).with_name("proposal_args.json").read_text())["label_chars"]
_LABEL_NAMES = ("yes_label", "no_label")
LABELS: dict[str, dict[str, object]] = {
    "yes_label": {"type": "string", "maxLength": LABEL_CHARS, "description": "your short name for the button that says yes, which carries this out"},
    "no_label": {"type": "string", "maxLength": LABEL_CHARS, "description": "your short name for the button that says no, which drops this for good"}}
PROPERTIES: dict[str, dict[str, object]] = {
    "unasked": {"type": "boolean", "description": "true if they did not ask for this"}, **LABELS}
_TAKERS = ("remind", "change_reminder", "remind_on_money", "watch", "house_change")
_LABEL_TAKERS = ("money_categorise", "money_note")


def of(arguments: Mapping[str, object], known: bool | None) -> bool | None:
    """`known` when code knows, else the `unasked` argument when she gave a boolean."""
    if known is not None:
        return known
    given = arguments.get("unasked")
    return given if isinstance(given, bool) else None


def labels(arguments: Mapping[str, object], read_outside: str | None) -> tuple[str | None, str | None]:
    """The yes and no labels the arguments give; neither when `read_outside` says the turn has read outside words."""
    if read_outside is not None:
        return None, None
    yes, no = (_label(arguments.get(name)) for name in _LABEL_NAMES)
    return yes, no


def _label(given: object) -> str | None:
    if not isinstance(given, str):
        return None
    text = given.strip()
    return text if text and text.isprintable() and len(text) <= LABEL_CHARS else None


def labelled[P: Payload](proposal: Proposal[P], arguments: Mapping[str, object], read_outside: str | None) -> Proposal[P]:
    """`proposal` with the labels `arguments` give it. None for held calls of more than one, which one name cannot
    cover, or of a tool that was not offered them, whose argument of that name is its own."""
    held = proposal.payload.calls if isinstance(proposal.payload, HeldCalls) else ()
    unnamed = len(held) > 1 or any(c.tool not in (*_TAKERS, *_LABEL_TAKERS) for c in held)
    yes, no = (None, None) if unnamed else labels(arguments, read_outside)
    return replace(proposal, yes_label=yes, no_label=no)


def marked[P: Payload](proposal: Proposal[P], arguments: Mapping[str, object], known: bool | None) -> Proposal[P]:
    """`proposal` with what the arguments of the call making it say of it, inside the turn's `tainted.bound`."""
    return replace(labelled(proposal, arguments, tainted.current()), unasked=of(arguments, known))


def without(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """`arguments` of the tool `name` as a held call keeps and shows them: without those of these that are its own."""
    own = tuple(PROPERTIES) if name in _TAKERS else _LABEL_NAMES if name in _LABEL_TAKERS else ()
    return {k: v for k, v in arguments.items() if k not in own}
