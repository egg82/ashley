"""Where each piece stands in its chain of versions: worked out on read from the bench's `version_of` links (from the
newer piece to the one it was made from), never stored, so a new version or an unlinked one changes no number that a
write could forget."""

from collections.abc import Iterable
from dataclasses import dataclass

from .links import PieceLink
from .saves import VERSION_OF


@dataclass(frozen=True)
class Version:
    """`number` is the piece's place in its chain, 1 for a piece made from none; `of` is the piece it was made from,
    None for the first."""

    number: int
    of: int | None


def versions(links: Iterable[PieceLink], pieces: Iterable[int]) -> dict[int, Version]:
    """The version of each of `pieces`, walked over every `version_of` link the bench holds, whether or not the older
    pieces are still on the layout. A piece linked `version_of` several is taken as made from the oldest of them (the
    lowest id); a chain that loops back on itself stops counting where it would repeat a piece."""
    made_from: dict[int, int] = {}
    for k in links:
        if k.kind == VERSION_OF and k.from_id != k.to_id:
            made_from[k.from_id] = min(k.to_id, made_from.get(k.from_id, k.to_id))
    found: dict[int, Version] = {}
    for piece in pieces:
        seen = {piece}
        step = made_from.get(piece)
        while step is not None and step not in seen:
            seen.add(step)
            step = made_from.get(step)
        found[piece] = Version(len(seen), made_from.get(piece))
    return found
