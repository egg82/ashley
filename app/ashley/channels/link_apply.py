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
from ..conversations.conversations import ConversationError, Conversations
from ..conversations.model import NewTurn
from ..senses.outside_record import Cause
from ..tidy.tidy import Finding, Tidy, TidyUnavailable
from ..workshop.commands import Link
from ..workshop.model import HER, Owner, thread_of
from ..workshop.workshop import Workshop, WorkshopError

log = logging.getLogger("ashley.tidy")


async def apply_held(owner: Owner, bench_id: int) -> int:
    """How many links were made. Nothing for a closed bench or one with none held. Raises BenchNotFound; any other failure
    puts the proposals back to be tried at the next opening and is logged `tidy.links_applied` with `outcome=failed`."""
    started = time.monotonic()
    shop, tidy = services.get(Workshop), services.get(Tidy)
    if (await shop.read(owner, bench_id)).bench.closed_at is not None:
        return 0
    try:
        taken = await tidy.take_links(bench_id)
    except TidyUnavailable:
        return 0
    if not taken:
        return 0
    made, outcome = 0, "ok"
    try:
        made = await _make(owner, bench_id, taken)
    except (WorkshopError, ConversationError):
        outcome = "failed"
        await _put_back(tidy, bench_id, taken)
    logs.info(log, "tidy.links_applied", bench=bench_id, outcome=outcome, taken=len(taken), made=made,
              duration_ms=round((time.monotonic() - started) * 1000))
    return made


async def _make(owner: Owner, bench_id: int, taken: tuple[Finding, ...]) -> int:
    said = "; ".join(f"piece {f.piece_id} {f.link_kind} piece {f.by_piece_id} ({f.why})" for f in taken)
    talk = await services.get(Conversations).for_thread(owner.household_id, thread_of(bench_id), "brainstorm",
                                                        [owner.person_id], channel="web")
    turn = await services.get(Conversations).add_turn(talk.id, NewTurn(
        author="household", text=f"While the bench was idle, linked pieces that belong together: {said}.",
        heard="private", owner_id=owner.person_id, cause=Cause("bench", bench_id)))
    by = replace(HER, turn=turn.id)
    made = 0
    for f in taken:
        assert f.link_kind is not None and f.by_piece_id is not None
        applied = await services.get(Workshop).apply(owner, bench_id, Link(by, f.piece_id, f.link_kind, f.by_piece_id))
        made += applied.outcome == "accepted"
    return made


async def _put_back(tidy: Tidy, bench_id: int, taken: tuple[Finding, ...]) -> None:
    try:
        await tidy.return_links(bench_id, tuple(f.id for f in taken))
    except TidyUnavailable:
        pass
