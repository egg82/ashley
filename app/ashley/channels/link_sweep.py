"""The link sweep, a singleton under the lease `bench_links`: it finds open benches nobody has used for `link_idle_s` that
have at least `link_min_pieces` text pieces, `link_unlinked_share` or more of them in no link (`Tidy.link_candidates`,
from rows alone), and has a model (task `bench_links`, the routes of her bench turns) propose links between them. The
proposals are stored as `link` findings and the bench is not changed; they are made for her when the bench is next
opened (`channels.link_apply`). A bench is read once after each time it is used: the sweep records it proposed, with or without
proposals, and a model out of reach leaves the bench for the next tick.

Logs `tidy.links` per bench with its id, outcome (`ok`, `unchanged`, `unavailable`, `refused`, `rejected`, `bench_gone`),
the pieces sent, the proposals kept and duration_ms. Never a title, a reason or a piece's text."""

import asyncio
import logging
import time

from .. import logs, services
from ..inference.inference import Inference, InferenceRefused, InferenceRejected, InferenceUnavailable
from ..inference.model import Task
from ..tidy import config as tidy_config
from ..tidy.link_pointer import Proposed, ask, check
from ..tidy.tidy import LinkCandidate, Tidy, TidyUnavailable
from ..workshop import rules as workshop_rules
from ..workshop.model import Owner
from ..workshop.workshop import BenchNotFound, Workshop, WorkshopUnavailable

log = logging.getLogger("ashley.tidy")
NAME = "bench_links"
TASK: Task = "bench_links"
CONFIG = tidy_config.load()
KINDS = workshop_rules.load().link_kinds


async def run() -> None:
    """The lease body: a tick, then `link_tick_s`, until cancelled."""
    while True:
        await tick(CONFIG)
        await asyncio.sleep(CONFIG.link_tick_s)


async def tick(config: tidy_config.TidyConfig = CONFIG) -> int:
    """One sweep: the benches `Tidy.link_candidates` names, at most `link_per_tick`, one after another. How many were read;
    a record that cannot be reached ends it, logged `tidy.links_unavailable`."""
    try:
        due = await services.get(Tidy).link_candidates(config.kinds, config.link_min_pieces, config.link_unlinked_share,
                                                       config.link_idle_s, config.link_per_tick)
    except TidyUnavailable:
        logs.warning(log, "tidy.links_unavailable")
        return 0
    for candidate in due:
        await _bench(candidate, config)
    return len(due)


async def _bench(candidate: LinkCandidate, config: tidy_config.TidyConfig) -> None:
    started = time.monotonic()
    outcome, sent, kept = "unavailable", 0, 0
    try:
        outcome, sent, kept = await _propose(candidate, config)
    except (TidyUnavailable, WorkshopUnavailable):
        pass
    except BenchNotFound:
        outcome = "bench_gone"
    logs.info(log, "tidy.links", bench=candidate.bench_id, outcome=outcome, pieces=sent, kept=kept,
              duration_ms=round((time.monotonic() - started) * 1000))


async def _propose(candidate: LinkCandidate, config: tidy_config.TidyConfig) -> tuple[str, int, int]:
    tidy = services.get(Tidy)
    view = await services.get(Workshop).read(Owner(candidate.household_id, candidate.owner_id), candidate.bench_id)
    asked = None if view.bench.closed_at is not None else ask(view.pieces, view.links, KINDS, config)
    if asked is None:
        await tidy.propose(candidate.household_id, candidate.bench_id, ())
        return "unchanged", 0, 0
    try:
        proposed = await services.get(Inference).generate(TASK, asked.prompt, Proposed)
    except InferenceRejected:
        await tidy.propose(candidate.household_id, candidate.bench_id, ())
        return "rejected", len(asked.seen), 0
    except (InferenceUnavailable, InferenceRefused) as e:
        return ("refused" if isinstance(e, InferenceRefused) else "unavailable"), len(asked.seen), 0
    skip = {frozenset((k.from_id, k.to_id)) for k in view.links}
    skip |= {frozenset((f.piece_id, f.by_piece_id)) for f in await tidy.findings(candidate.bench_id)
             if f.kind == "link" and f.by_piece_id is not None}
    found = check(proposed, asked.seen, KINDS, skip, config)
    await tidy.propose(candidate.household_id, candidate.bench_id, found)
    return "ok", len(asked.seen), len(found)
