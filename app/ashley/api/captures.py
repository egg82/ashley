"""A capture on a project (a `capture` piece, `ashley.workshop.capture`), for the bench's own person: the file piece it
names, reduced to one window (`ashley.workshop.captures`) on every request. The file is found through the stored piece, so
a page never names one. What the file states is told as stated; the piece's own sample rate, labels and units fill only
what it leaves out, and the answer says so."""

import logging
import time
from collections.abc import Sequence
from dataclasses import replace
from typing import Annotated, Any

from fastapi import APIRouter, Query, Response
from fastapi.responses import JSONResponse

from .. import logs, services
from ..files.intake import key_of
from ..workshop.capture import CaptureRef, Named, reference_of
from ..workshop.captures.model import BUCKETS, MAX_BUCKETS, MAX_SECONDS, Channel, Clock
from ..workshop.captures.read import Read, Summary, read
from ..workshop.captures.reduce import Seen, Total
from ..workshop.model import Owner, Piece
from ..workshop.stored_file import file_of
from ..workshop.workshop import BenchNotFound, Workshop, WorkshopError
from .benches import BENCH_ERRORS, not_found, owner_of, unavailable
from .capture_models import CaptureChannel, CaptureEdges, CapturePoint, CapturePulse, CaptureShown, CaptureSpread
from .models import ErrorResponse
from .person import Person

router = APIRouter()
log = logging.getLogger("ashley.api")
_ERRORS: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "`unauthorized`: no live session"}, **BENCH_ERRORS,
    404: {"model": ErrorResponse, "description": "`not_found`: no capture piece of this person's has that id"},
    503: {"model": ErrorResponse, "description": "`unavailable`: the bench cannot be read"}}


@router.get("/api/benches/{bench_id}/pieces/{piece_id}/capture", response_model=CaptureShown, responses=_ERRORS)
async def piece_capture(signed_in: Person, bench_id: int, piece_id: int, response: Response,
                        start: Annotated[float | None, Query(allow_inf_nan=False)] = None,
                        end: Annotated[float | None, Query(allow_inf_nan=False)] = None,
                        buckets: Annotated[int, Query(ge=1, le=MAX_BUCKETS)] = BUCKETS) -> CaptureShown | JSONResponse:
    """200 `CaptureShown`: the window `start` to `end`, in the unit the last answer told, cut to the capture (all of it when
    left out or empty), in about `buckets` stretches; 401 `unauthorized`; 404 `not_found`; 503 `unavailable`."""
    owner = owner_of(signed_in)
    try:
        view = await services.get(Workshop).read(owner, bench_id)
    except BenchNotFound:
        return not_found()
    except WorkshopError:
        return unavailable()
    held = (*view.pieces, *view.shelf)
    piece = next((p for p in held if p.id == piece_id and p.kind == "capture"), None)
    ref = None if piece is None else reference_of(piece.text.body)
    if ref is None:
        return not_found()
    response.headers["Cache-Control"] = "no-store"
    return await shown(owner, bench_id, piece_id, ref, held, start, end, buckets)


async def of_look(owner: Owner, bench_id: int, pieces: Sequence[Piece], held: Sequence[Piece]) -> dict[int, CaptureShown]:
    """Every capture among `pieces`, whole, by piece id, for the page a look photographs: read one after another within
    one `MAX_SECONDS`, so a look is never held up by more."""
    until = time.monotonic() + MAX_SECONDS
    refs = [(p.id, reference_of(p.text.body)) for p in pieces if p.kind == "capture"]
    return {i: await shown(owner, bench_id, i, ref, held, seconds=max(0.0, until - time.monotonic()))
            for i, ref in refs if ref is not None}


async def shown(owner: Owner, bench_id: int, piece_id: int, ref: CaptureRef, held: Sequence[Piece], start: float | None = None,
                end: float | None = None, buckets: int = BUCKETS, seconds: float = MAX_SECONDS) -> CaptureShown:
    """The capture `ref` names among the pieces `held`, over the window asked."""
    began = time.monotonic()
    source = next((p for p in held if p.id == ref.file and p.kind == "file"), None)
    file = None if source is None else file_of(source.text.body)
    if file is None:
        got = CaptureShown(state="gone")
    else:
        found = await read(key_of(owner.household_id, file.sha256), file.size,
                           lambda summary: _window(summary, ref, start, end), buckets, seconds)
        got = _shown(found, ref) if isinstance(found, Read) else CaptureShown(state=found)
    logs.info(log, "capture.piece", person=owner.person_id, bench=bench_id, piece=piece_id, state=got.state,
              made_as=got.made_as, size=None if file is None else file.size, channels=len(got.channels),
              ms=int((time.monotonic() - began) * 1000))
    return got


def _clock(summary: Summary, ref: CaptureRef) -> tuple[Clock, float]:
    """The file's clock and how many of its numbers make one of the unit told."""
    clock = summary.clock
    if clock.den is not None:
        return clock, clock.den / clock.num
    if clock.counts_samples and ref.sample_rate is not None:
        return replace(clock, den=1), ref.sample_rate
    return clock, 1.0


def _window(summary: Summary, ref: CaptureRef, start: float | None, end: float | None) -> tuple[float, float]:
    first, last = summary.first or 0.0, summary.last
    per = _clock(summary, ref)[1]
    low = first if start is None else min(max(start * per, first), last)
    high = last if end is None else min(max(end * per, first), last)
    return (low, high) if low < high else (first, last)


def _shown(found: Read, ref: CaptureRef) -> CaptureShown:
    summary = found.summary
    clock, per = _clock(summary, ref)
    state = "damaged" if not summary.whole else "empty" if summary.first is None else "shown"
    seen = found.seen or tuple(Seen() for _ in summary.channels)
    return CaptureShown(
        state=state, made_as=summary.made_as, time_unit="s" if clock.den is not None else "samples" if clock.counts_samples else None,
        time_given=clock.den is not None and summary.clock.den is None, span_start=(summary.first or 0.0) / per,
        span_end=summary.last / per, window_start=found.start / per, window_end=found.end / per, left_out=summary.left_out,
        channels=[_channel(c, t, s, per, ref.channels.get(c.name, Named()))
                  for c, t, s in zip(summary.channels, summary.totals, seen, strict=True)])


def _channel(channel: Channel, total: Total, seen: Seen, per: float, said: Named) -> CaptureChannel:
    given = channel.sort == "value" and channel.unit is None and said.unit is not None
    pulse = total.narrowest
    return CaptureChannel(
        name=channel.name, label=said.label, sort=channel.sort, unit=said.unit if given else channel.unit, unit_given=given,
        stepped=channel.stepped, change_count=total.changes,
        narrowest=None if pulse is None else CapturePulse(at_time=pulse[0] / per, width=pulse[1] / per),
        lowest=total.lowest, highest=total.highest, missing=total.missing, level_before=seen.before_level,
        before=_point(seen.before, per), after=_point(seen.after, per),
        edges=[CaptureEdges(first_at=c.first / per, last_at=c.last / per, count=c.count, level_after=c.level) for c in seen.changes],
        spreads=[CaptureSpread(at_time=s.at / per, lowest=s.lowest, highest=s.highest, first_value=s.first, last_value=s.last)
                 for s in seen.spreads])


def _point(told: tuple[float, float | None] | None, per: float) -> CapturePoint | None:
    return None if told is None else CapturePoint(at_time=told[0] / per, sample=told[1])
