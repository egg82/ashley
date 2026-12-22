"""Making the sweep's held proposals (`link_sweep`) when a bench is opened: no turn is needed, and nothing waits for her.
`apply_held` takes the bench's unsettled `link` findings (`Tidy.take_links`, which of two openers at once only one gets),
records one household turn on the bench's talk saying what was linked and why (`Cause("bench", id)`), and makes each link
that still holds as hers in that turn, so the stage log shows them as one change and `Workshop.undo_turn` takes them back
together. A link the person undoes is not proposed again: the finding stays settled.

Logs `tidy.links_applied` with the bench id, the proposals taken, the links made and duration_ms; never a title or a reason."""

import logging
import time
from dataclasses import replace

from .. import logs, services
from ..conversations.conversations import Conversations
from ..conversations.model import NewTurn
from ..senses.outside_record import Cause
from ..tidy.tidy import Finding, Tidy
from ..workshop.commands import Link
from ..workshop import rules as workshop_rules
from ..workshop.model import HER, Owner, thread_of
from ..workshop.workshop import BenchView, Workshop

log = logging.getLogger("ashley.tidy")
KINDS = dict(workshop_rules.load().link_kinds)


async def apply_held(owner: Owner, bench_id: int) -> int:
    """How many links were made. Nothing for a closed bench or one with none held. Raises BenchNotFound from the read; for
    any other failure it raises nothing: the proposals are put back to be tried at the next opening, and it is logged
    `tidy.links_applied` with `outcome=failed` and the exception's type and traceback. Links a failed try made stay made
    and the next try skips them."""
    started = time.monotonic()
    view = await services.get(Workshop).read(owner, bench_id)
    if view.bench.closed_at is not None:
        return 0
    tidy = services.get(Tidy)
    taken: tuple[Finding, ...] = ()
    made, outcome = 0, "ok"
    try:
        taken = await tidy.take_links(bench_id)
        if taken:
            made = await _make(owner, bench_id, view, taken)
    except Exception as e:
        outcome = "failed"
        logs.error(log, "tidy.links_failed", exc=True, bench=bench_id, error=type(e).__name__)
        await _put_back(tidy, bench_id, taken)
    if taken or outcome == "failed":
        logs.info(log, "tidy.links_applied", bench=bench_id, outcome=outcome, taken=len(taken), made=made,
                  duration_ms=round((time.monotonic() - started) * 1000))
    return made


def _sentence(f: Finding, titles: dict[int, str]) -> str:
    """"Wiring diagram, part of Pump bracket (why)", in the pieces' titles and the kind's label."""
    kind = KINDS[f.link_kind or ""].lower()
    return f"{titles[f.piece_id]}, {kind} {titles[f.by_piece_id or 0]} ({f.why.rstrip('.')})"


async def _make(owner: Owner, bench_id: int, view: BenchView, taken: tuple[Finding, ...]) -> int:
    titles = {p.id: p.text.title.strip() or f"an untitled {p.kind}" for p in view.pieces}
    held = {frozenset((k.from_id, k.to_id)) for k in view.links}
    todo = [f for f in taken if f.link_kind in KINDS and f.by_piece_id is not None and f.piece_id in titles
            and f.by_piece_id in titles and frozenset((f.piece_id, f.by_piece_id)) not in held]
    if not todo:
        return 0
    said = "; ".join(_sentence(f, titles) for f in todo)
    talk = await services.get(Conversations).for_thread(owner.household_id, thread_of(bench_id), "brainstorm",
                                                        [owner.person_id], channel="web")
    turn = await services.get(Conversations).add_turn(talk.id, NewTurn(
        author="household", text=f"While the pieces sat idle, linked pieces that belong together. {said}.",
        heard="private", owner_id=owner.person_id, cause=Cause("bench", bench_id)))
    by = replace(HER, turn=turn.id)
    made = 0
    for f in todo:
        applied = await services.get(Workshop).apply(owner, bench_id,
                                                     Link(by, f.piece_id, f.link_kind or "", f.by_piece_id or 0))
        made += applied.outcome == "accepted"
    return made


async def _put_back(tidy: Tidy, bench_id: int, taken: tuple[Finding, ...]) -> None:
    try:
        if taken:
            await tidy.return_links(bench_id, tuple(f.id for f in taken))
    except Exception:
        logs.error(log, "tidy.links_failed", exc=True, bench=bench_id, error="put_back")
