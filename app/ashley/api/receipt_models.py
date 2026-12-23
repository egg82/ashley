"""What code shows beside a turn, on the wire (`conversations.model.Receipts`, `conversations.model.AgreedOutcome`): one
schema each for every route that carries it."""

from typing import Literal, get_args

from pydantic import BaseModel

from ..conversations.model import AgreedCall, AgreedOutcome, Fact, Receipt, Receipts, Shown, trail
from ..find.model import Kind


class WireReceipt(BaseModel):
    """One change: `headline` is the tool's plain label (for a bench, code's count of what her commands did there),
    `detail` code's own summary of the call (null where the reply was shared), `why` the reason it ran or waits, when
    there is one, and `bench_id` the bench it is on (`/workshop/{bench_id}`), null off a bench."""

    headline: str
    detail: str | None
    why: str | None
    bench_id: int | None


class WireFact(BaseModel):
    """A row of a bench's facts piece shown beside her reply, once: a choice, or a guessed number a check of the
    turn's run rests on (its `value` with its unit). `label` and `value` as she set them, and `option_values`, each a tap
    that sets the row (`PUT /api/benches/{bench_id}/pieces/{piece_id}/choices/{name}`); empty when the row has none,
    as a number's."""

    bench_id: int
    piece_id: int
    name: str
    label: str
    value: str
    option_values: list[str]


class WireReceipts(BaseModel):
    """The changes that ran without asking (`ran`) and the calls waiting for the person's OK (`held`, each with its
    summary in full: the person agrees to what code wrote). `proposal_id` is the held proposal, null when nothing is
    held; whether it can still be agreed to is `ChatConversationTurn.agree`. `choice_rows` the rows of a bench shown to
    the person this turn, as they stood then. `changed` what the turn's own calls changed, set by code from what the
    tools did and never from her words, so a claim of hers with nothing here is one no tool backs."""

    ran: list[WireReceipt]
    held: list[WireReceipt]
    proposal_id: int | None
    choice_rows: list[WireFact]
    changed: list[WireReceipt]


def wire_receipts(receipts: Receipts | None) -> WireReceipts | None:
    return None if receipts is None else WireReceipts(
        ran=[_wire(r) for r in receipts.done], held=[_wire(r) for r in receipts.held], proposal_id=receipts.proposal_id,
        choice_rows=[_wire_fact(f) for f in receipts.facts], changed=[_wire(r) for r in receipts.changed])


def _wire_fact(fact: Fact) -> WireFact:
    return WireFact(bench_id=fact.bench_id, piece_id=fact.piece_id, name=fact.name, label=fact.label, value=fact.value,
                    option_values=list(fact.options))


def _wire(receipt: Receipt) -> WireReceipt:
    return WireReceipt(headline=receipt.headline, detail=receipt.detail, why=receipt.why, bench_id=receipt.bench_id)


class WireAgreedCall(BaseModel):
    """One thing the person answered by a tap, a held call or any other proposal: `summary`, code's own words for it as the
    person was shown it, and whether it `ran`, `failed`, was `not_run` (not offered where it was agreed) or was `declined`
    (they tapped No thanks; it never runs). Never what a call returned."""

    summary: str
    status: Literal["ran", "failed", "not_run", "declined"]


class WireAgreed(BaseModel):
    """What became of a proposal the person answered by a tap, shown beside their answering turn and never as her words:
    `carried`, each held call in the order it was held, or `interrupted` true with none when the run stopped partway, so any of
    them may or may not have taken effect."""

    carried: list[WireAgreedCall]
    interrupted: bool


def wire_agreed(outcome: AgreedOutcome) -> WireAgreed:
    return WireAgreed(carried=[_wire_call(c) for c in outcome.calls], interrupted=outcome.interrupted)


def _wire_call(call: AgreedCall) -> WireAgreedCall:
    return WireAgreedCall(summary=call.summary, status=call.status)


class BroughtUp(BaseModel):
    """One thing her turn brought up beside her words, which a page draws as a card of that `kind`: `ref` is the id the
    kind's own read names it by (for `printer`, `HousePrinter.printer_id` in `GET /api/house/printers`; for `person`, the
    signed-in person's own id; for `fact`, a `MemoryFact.id` in `GET /api/memory/facts`, a fact her reply cited from what
    `find` returned; for `web`, the page's own address, as a search of this turn returned it; for `errand`, `errand:<id>`
    or `open_errand:<first check>`, the card `GET /api/work/errands/{kind}/{id}` reads, for the person it is for; for
    `turn`, `<conversation id>/<turn id>`, a line of `GET /api/chat/conversations/{id}`; for `bench`, a bench's id, or
    `<bench id>/<piece id>` for a piece on it, read by `GET /api/benches/{id}`).
    `title` is set for `web` alone: the title the search gave the page, absent when it gave none. It is text written by
    strangers, to be shown as text."""

    kind: Literal["printer", "person", "fact", "web", "errand", "turn", "bench"]
    ref: str
    title: str | None = None


def wire_brought_up(shown: tuple[Shown, ...]) -> list[BroughtUp]:
    """Every card of `shown`; a search's trail is not one (`wire_searched`)."""
    return [BroughtUp(kind=s.kind, ref=s.ref, title=s.title) for s in shown if s.kind != "searched"]


class SearchedSource(BaseModel):
    """What her searches on a turn made of one source (`find`). `found_count` is the most records any one of them got
    from it, never a sum; null when it could not be reached and no search got a record from it, which is not the same as
    0, found nothing. `missed` is true when at least one search could not reach it. No query, title or id."""

    find_source: Kind
    found_count: int | None
    missed: bool


_SOURCES: dict[str, Kind] = {k: k for k in get_args(Kind)}


def wire_searched(shown: tuple[Shown, ...]) -> list[SearchedSource]:
    """The trail of `shown`, a source this build does not know left out."""
    return [SearchedSource(find_source=_SOURCES[s.source], found_count=s.found, missed=s.missed)
            for s in trail(shown) if s.source in _SOURCES]
