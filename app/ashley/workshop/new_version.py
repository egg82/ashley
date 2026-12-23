"""A change made as a new version: the new text added as a piece of the old one's kind and linked `version_of` it, so
the old piece never changes and the chain's numbers follow on read (`versions`). Two ordinary commands, Add then
Link, logged and undone like any; an interactive piece's mark goes with a body left unchanged; a Link refused takes its Add back, so the bench is left as it was."""

from dataclasses import replace
from typing import Literal

from .. import services
from .bench_file import needs_bytes
from .commands import Add, Link, Undo
from .model import By, Owner, Text
from .rules import Rules
from .saves import VERSION_OF
from .workshop import Applied, Workshop

Untried = Literal["not_on_layout", "needs_bytes"]
"""Why nothing was tried: the piece is not on the layout, or it is of a kind only an upload makes (`needs_bytes`)."""


async def add_version(owner: Owner, bench_id: int, piece_id: int, by: By, text: Text, rules: Rules) -> Applied | Untried:
    """Piece `piece_id`'s next version, `text`, made by `by`: the Link as decided, its `piece_id` the new piece; the
    Add when that was refused; or why nothing was tried. Raises BenchNotFound, BenchClosed, WorkshopUnavailable."""
    shop = services.get(Workshop)
    old = next((p for p in (await shop.read(owner, bench_id)).pieces if p.id == piece_id), None)
    if old is None:
        return "not_on_layout"
    if needs_bytes(rules, old.kind):
        return "needs_bytes"
    kind = rules.kinds.get(old.kind)
    if kind is not None and kind.format == "interactive" and text.body == old.text.body:
        by = replace(by, outside=by.outside or old.outside)
    added = await shop.apply(owner, bench_id, Add(by, old.kind, text, old.place.size))
    if added.outcome != "accepted" or added.piece_id is None:
        return added
    linked = await shop.apply(owner, bench_id, Link(by, added.piece_id, VERSION_OF, piece_id))
    if linked.outcome != "accepted":
        await shop.apply(owner, bench_id, Undo(by, added.seq))
        return linked
    return Applied(linked.seq, linked.outcome, added.piece_id, linked.effect)
