"""What her commands of a turn did to the bench the turn is on, shown beside her reply as one change (`Receipts.changed`):
counted from the bench's command log (`Workshop.turn_changes`), never from her words, so a turn that says it changed the
bench when no command did shows nothing. The words are data, `bench_changes.json` beside this module."""

import json
import logging
from dataclasses import dataclass
from pathlib import Path

from .. import logs, services
from ..receipts import Receipt
from ..workshop.model import Owner
from ..workshop.workshop import Workshop, WorkshopError
from . import chat_turns
from .model import Inbound

log = logging.getLogger("ashley.channels")
FILE = Path(__file__).with_name("bench_changes.json")


@dataclass(frozen=True)
class Words:
    """The headline for pieces `added`, other changes alone (`changed`), or `both`, each taking `{title}` and
    `{pieces}`/`{changes}`; and the singular and plural of `piece` and `change`."""

    added: str
    changed: str
    both: str
    piece: tuple[str, str]
    change: tuple[str, str]


def load() -> Words:
    """`bench_changes.json`. Raises ValueError unless it holds exactly the three headlines and the two word pairs."""
    raw = json.loads(FILE.read_text())
    if set(raw) != {"added", "changed", "both", "piece", "change"}:
        raise ValueError("bench_changes.json has exactly added, changed, both, piece and change")
    pairs = {k: tuple(str(w) for w in raw[k]) for k in ("piece", "change")}
    if any(len(p) != 2 for p in pairs.values()):
        raise ValueError("piece and change are each a singular and a plural")
    return Words(str(raw["added"]), str(raw["changed"]), str(raw["both"]), (pairs["piece"][0], pairs["piece"][1]),
                 (pairs["change"][0], pairs["change"][1]))


WORDS = load()


@dataclass(frozen=True)
class Changes:
    """What her commands of one turn did to `bench`, titled `title`: pieces `added`, and `other` changes."""

    bench: int
    title: str
    added: int
    other: int


async def made(inbound: Inbound, turn_id: int) -> tuple[Receipt, ...]:
    """The one change her commands of turn `turn_id` made on the bench the turn is on, naming that bench, as `counted`
    finds it."""
    return receipts(await counted(inbound, turn_id))


async def counted(inbound: Inbound, turn_id: int) -> Changes | None:
    """What her commands of turn `turn_id` did to the bench `inbound`'s page is on, or its chat's (`chat_turns.bench_of`);
    None off a bench, without a known speaker, for a turn whose commands changed nothing, or when the workshop cannot be
    read (logged `bench.changes_unavailable` with the bench and the error's type). Logs `bench.changes` with the bench
    and the counts."""
    bench = await chat_turns.bench_of(inbound)
    if bench is None or inbound.speaker_id is None:
        return None
    try:
        got = await services.get(Workshop).turn_changes(Owner(inbound.household_id, inbound.speaker_id), bench, turn_id)
    except WorkshopError as e:
        logs.warning(log, "bench.changes_unavailable", bench=bench, error=type(e).__name__)
        return None
    added = got.counts.get("add", 0)
    other = sum(got.counts.values()) - added
    if not added and not other:
        return None
    logs.info(log, "bench.changes", bench=bench, turn=turn_id, added=added, other=other)
    return Changes(bench, got.title, added, other)


def receipts(changes: Changes | None) -> tuple[Receipt, ...]:
    """The one change `changes` shows beside her reply, naming its bench; none for None."""
    if changes is None:
        return ()
    return (Receipt(headline(changes.title, changes.added, changes.other), bench_id=changes.bench),)


def headline(title: str, added: int, other: int, words: Words = WORDS) -> str:
    """The line for `added` pieces and `other` changes on the bench called `title`; at least one is above 0."""
    pieces = f"{added} {words.piece[added != 1]}"
    changes = f"{other} {words.change[other != 1]}"
    form = words.both if added and other else words.added if added else words.changed
    return form.format(title=title, pieces=pieces, changes=changes)
