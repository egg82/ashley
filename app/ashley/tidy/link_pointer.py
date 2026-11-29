"""The model's pass over an idle bench's text pieces for the link sweep: the prompt it is given, the structured reply it must
give, and the check that every link it proposes joins two pieces that were sent, of a kind the workshop has, not already
linked and not already proposed. The model only proposes; nothing on the bench changes until the bench is opened."""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field

from ..inference.model import DEFAULT_VARIANT, Message, Prompt, SystemPrompt
from ..workshop.links import PieceLink
from ..workshop.model import Piece
from .config import TidyConfig
from .tidy import NewFinding

SYSTEM = (
    "You read the pieces of a working bench that nobody has touched for a while, and propose links between pieces that "
    "belong together, so the bench shows how its parts relate. A link says piece `piece_id` is `kind` of piece "
    "`other_piece_id`, read in that order; the kinds you may use are listed with the pieces.\n\n"
    "Propose a link only when the pieces' own text shows the relation: a step or section that is part of a plan, a script "
    "or note that works from another piece's output or config, a newer version of something an older piece holds. "
    "Do not link pieces only because they are about the same subject. Leave out a pair already linked. Give each link a "
    "reason of a few words. Pieces that stand alone get nothing, and an empty list is a complete answer."
)


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    piece_id: int
    other_piece_id: int
    kind: str = Field(description="One of the link kinds listed.")
    why: str = Field(description="A few words saying how the two pieces relate.")


class Proposed(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    links: list[Proposal]


@dataclass(frozen=True)
class Asked:
    """What a sweep sent: the prompt, and the ids of the pieces in it."""

    prompt: Prompt
    seen: frozenset[int]


def ask(pieces: Sequence[Piece], links: Iterable[PieceLink], kinds: Mapping[str, str], config: TidyConfig) -> Asked | None:
    """The prompt over the text pieces of `config.kinds`, each cut to `link_excerpt_chars` and the whole to
    `max_total_chars`, with the link kinds and the links already made; None when the bench has no such piece or the
    workshop has no link kind."""
    chosen: dict[int, str] = {}
    spent = 0
    for p in pieces:
        excerpt = p.text.body[:config.link_excerpt_chars]
        if p.kind in config.kinds and excerpt.strip() and spent + len(excerpt) <= config.max_total_chars:
            chosen[p.id] = excerpt
            spent += len(excerpt)
    if not chosen or not kinds:
        return None
    by_id = {p.id: p for p in pieces}
    held = "\n".join(f"{k.from_id} {k.kind} {k.to_id}" for k in links) or "none"
    parts = [f'Piece {i} ({by_id[i].kind}) "{by_id[i].text.title}"\n{chosen[i]}' for i in chosen]
    text = ("Link kinds:\n" + "\n".join(f"- {name}: {label}" for name, label in kinds.items())
            + f"\n\nLinks already made (from kind to):\n{held}\n\n=====\n\n" + "\n\n=====\n\n".join(parts))
    return Asked(Prompt(system={DEFAULT_VARIANT: SystemPrompt(SYSTEM)}, messages=(Message("person", text),)),
                 frozenset(chosen))


def check(proposed: Proposed, seen: Collection[int], kinds: Collection[str], skip: Collection[frozenset[int]],
          config: TidyConfig) -> tuple[NewFinding, ...]:
    """The proposals that join two different pieces of `seen` by a kind in `kinds`, whose pair is not in `skip` (the pairs
    already linked or proposed, either way round) and is not proposed twice; the first `link_max_proposals` stand. The
    reason is cut to `max_why_chars`."""
    taken = set(skip)
    kept: list[NewFinding] = []
    for p in proposed.links:
        pair = frozenset((p.piece_id, p.other_piece_id))
        if len(pair) != 2 or not pair <= set(seen) or p.kind not in kinds or pair in taken:
            continue
        taken.add(pair)
        kept.append(NewFinding(p.piece_id, "link", "", p.other_piece_id, p.why.strip()[:config.max_why_chars], p.kind))
    return tuple(kept[:config.link_max_proposals])
