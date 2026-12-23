"""What code shows beside a turn, as a value: the shape `tools` builds and `conversations` stores. A leaf module so
neither imports the other."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, get_args

AgreedStatus = Literal["ran", "failed", "not_run", "declined"]
_STATUSES: dict[str, AgreedStatus] = {s: s for s in get_args(AgreedStatus)}
ShownKind = Literal["printer", "person", "fact", "web", "errand", "turn", "bench", "searched"]
"""The kinds of thing kept beside a turn of hers, each a card the client draws (its parts registry) but `searched`, one
entry of a search's trail (`searched`, `trail`)."""
_KINDS: dict[str, ShownKind] = {k: k for k in get_args(ShownKind)}


@dataclass(frozen=True)
class Shown:
    """One thing brought up beside her words, set by code from a tool's result and never read from her text: its `kind`
    and `ref`, the id the kind's own read names it by (a printer's id as the printing manager gives it, a person's own id,
    a remembered fact's id, a web page's address as a search returned it, an errand as `errand:<id>` for one asked once
    or `open_errand:<first check>` for one carried out over checks, the ids `GET /api/work/errands/{kind}/{id}` takes,
    a turn of a past conversation as `<conversation id>/<turn id>`, a bench as its id and a piece on one as
    `<bench id>/<piece id>`; an entry of a search's trail as `<source>/<count>` or `<source>/missed`).
    A new kind ships only once this reader is live on every pod, because an older pod reads what a newer one stores."""

    kind: ShownKind
    ref: str
    title: str | None = field(default=None, compare=False)
    """A web page's title as the search returned it, None for every other kind: outside text, only ever shown as text.
    Not part of which thing this is, so one address is brought up once."""

    def to_json(self) -> dict[str, str]:
        named = {} if self.title is None else {"title": self.title}
        return {"kind": self.kind, "ref": self.ref, **named}

    @staticmethod
    def from_json(raw: Mapping[str, Any]) -> "Shown | None":
        """The inverse of `to_json`; None for a kind this build does not know, which the caller leaves out and counts.
        Raises KeyError for a missing key."""
        kind, ref, title = _KINDS.get(raw["kind"]), str(raw["ref"]), raw.get("title")
        return None if kind is None else Shown(kind, ref, None if title is None else str(title))


_MISSED = "missed"


def searched(counts: Mapping[str, int], unreachable: Iterable[str]) -> tuple[Shown, ...]:
    """One search's trail: how many records each source that answered gave, and each that could not be reached. A source
    that was not asked is in neither, so has no entry."""
    found = (Shown("searched", f"{source}/{count}") for source, count in counts.items())
    return (*found, *(Shown("searched", f"{source}/{_MISSED}") for source in unreachable))


@dataclass(frozen=True)
class Searched:
    """What a turn's searches made of one source: `found`, the most records any one of them got from it (never a sum,
    since two searches can return the same records), and `missed`, that at least one could not reach it. `found` is None
    when no search that reached it got anything and one did not reach it, so it never reads as holding nothing."""

    source: str
    found: int | None
    missed: bool


def trail(shown: Iterable[Shown]) -> tuple[Searched, ...]:
    """The `searched` entries of `shown`, one `Searched` per source in the order first seen."""
    counts: dict[str, list[int]] = {}
    missed: set[str] = set()
    for entry in shown:
        if entry.kind != "searched":
            continue
        source, _, got = entry.ref.partition("/")
        found = counts.setdefault(source, [])
        if got == _MISSED:
            missed.add(source)
        else:
            found.append(int(got))
    best = {source: max(found, default=0) for source, found in counts.items()}
    return tuple(Searched(s, None if s in missed and not n else n, s in missed) for s, n in best.items())


@dataclass(frozen=True)
class Citable:
    """A record a tool call returned under `number`, which her reply cites it by (`Reply.cites`); `shown` is what it is
    shown as beside her words once cited, None for a record of a kind no card draws yet."""

    number: int
    shown: Shown | None

    def to_json(self) -> dict[str, object]:
        return {"number": self.number, "shown": None if self.shown is None else self.shown.to_json()}

    @staticmethod
    def from_json(raw: Mapping[str, Any]) -> "Citable":
        """The inverse of `to_json`; a card of a kind this build does not know reads as none, the number kept. Raises
        KeyError for a missing key."""
        shown = raw["shown"]
        return Citable(int(raw["number"]), None if shown is None else Shown.from_json(shown))


@dataclass(frozen=True)
class Receipt:
    """One change code shows beside her reply: `headline` is the tool's plain label (for a bench, code's count of what
    her commands did there), `detail` code's own summary of the call (None where the reply was shared), `why` the judge's
    reason when there is one, `bench_id` the bench the change is on, which the page links to; None off a bench."""

    headline: str
    detail: str | None = None
    why: str | None = None
    bench_id: int | None = None

    def to_json(self) -> dict[str, str | int | None]:
        return {"headline": self.headline, "detail": self.detail, "why": self.why, "bench_id": self.bench_id}

    @staticmethod
    def from_json(raw: Mapping[str, Any]) -> "Receipt":
        """The inverse of `to_json`; a receipt stored before `bench_id` reads with none. Raises KeyError when `headline`
        is missing."""
        detail, why, bench = raw.get("detail"), raw.get("why"), raw.get("bench_id")
        return Receipt(str(raw["headline"]), None if detail is None else str(detail), None if why is None else str(why),
                       None if bench is None else int(bench))


@dataclass(frozen=True)
class Fact:
    """A row of a bench's facts piece shown to the person beside her reply, once for its name and value
    (`ashley.workshop.commands.Surfaced`): `bench_id`, `piece_id`, the row's `name`, and its `label`, `value` and
    `options` as they were (`options` empty when it has none: a guessed number, or a choice with none); a tap on an
    option sets the row."""

    bench_id: int
    piece_id: int
    name: str
    label: str
    value: str
    options: tuple[str, ...] = ()

    def to_json(self) -> dict[str, object]:
        return {"bench_id": self.bench_id, "piece_id": self.piece_id, "name": self.name, "label": self.label,
                "value": self.value, "options": list(self.options)}

    @staticmethod
    def from_json(raw: Mapping[str, Any]) -> "Fact":
        """The inverse of `to_json`. Raises KeyError for a missing key."""
        return Fact(int(raw["bench_id"]), int(raw["piece_id"]), str(raw["name"]), str(raw["label"]), str(raw["value"]),
                    tuple(str(o) for o in raw["options"]))


@dataclass(frozen=True)
class Receipts:
    """What code shows beside her answer, kept with her turn and never part of her words: after a tainted turn, `done`
    the changes the action judge let run and `held` the calls waiting for the person's OK, in the order made; on a
    bench, `facts`, the rows shown to the person this turn; after any turn, `changed` what its own calls changed, each
    set by code from a tool's result or a bench's commands (`ToolResult.receipts`, `channels.bench_changes`), shown with
    what ran but never sent to a phone on its own, as a judged change is. At least one is non-empty; `proposal_id` is
    the held proposal, set exactly when `held` is non-empty. Raises ValueError otherwise."""

    done: tuple[Receipt, ...] = ()
    held: tuple[Receipt, ...] = ()
    proposal_id: int | None = None
    facts: tuple[Fact, ...] = ()
    changed: tuple[Receipt, ...] = ()

    @property
    def ran(self) -> tuple[Receipt, ...]:
        """Everything shown as done: what the judge let run, then what the turn's calls changed."""
        return (*self.done, *self.changed)

    def __post_init__(self) -> None:
        if not self.done and not self.held and not self.facts and not self.changed:
            raise ValueError("receipts show something")
        if bool(self.held) != (self.proposal_id is not None):
            raise ValueError("a proposal is named exactly when something is held")

    def to_json(self) -> dict[str, object]:
        return {"done": [r.to_json() for r in self.done], "held": [r.to_json() for r in self.held],
                "proposal_id": self.proposal_id, "facts": [f.to_json() for f in self.facts],
                "changed": [r.to_json() for r in self.changed]}

    @staticmethod
    def from_json(raw: Mapping[str, Any]) -> "Receipts":
        """The inverse of `to_json`; receipts stored before `facts` or `changed` read with none. Raises KeyError for a
        missing key, ValueError for receipts that show nothing."""
        return Receipts(tuple(Receipt.from_json(r) for r in raw["done"]), tuple(Receipt.from_json(r) for r in raw["held"]),
                        raw["proposal_id"], tuple(Fact.from_json(f) for f in raw.get("facts", ())),
                        tuple(Receipt.from_json(r) for r in raw.get("changed", ())))


@dataclass(frozen=True)
class AgreedCall:
    """One thing the person answered by a tap, a held call or any other proposal: its `summary` as they were shown it, and
    whether it `ran`, `failed` (the tool answered with an error), was `not_run` (the tool is not offered now) or was
    `declined` (they tapped No thanks, so it never runs). Never what a call returned."""

    summary: str
    status: AgreedStatus


@dataclass(frozen=True)
class AgreedOutcome:
    """What became of a proposal the person answered by a tap, kept with their answering turn and shown beside it, never as
    her words: each call in the order it was held, or `interrupted` when the runner carrying them out stopped partway,
    so any of them may or may not have taken effect and none is known. Raises ValueError for calls on an interrupted
    outcome."""

    calls: tuple[AgreedCall, ...] = ()
    interrupted: bool = False

    def __post_init__(self) -> None:
        if self.interrupted and self.calls:
            raise ValueError("an interrupted outcome knows no call")

    def to_json(self) -> dict[str, object]:
        return {"calls": [{"summary": c.summary, "status": c.status} for c in self.calls],
                "interrupted": self.interrupted}

    @staticmethod
    def from_json(raw: Mapping[str, Any]) -> "AgreedOutcome":
        """The inverse of `to_json`. Raises KeyError for a missing key or an unknown status."""
        return AgreedOutcome(tuple(AgreedCall(str(c["summary"]), _STATUSES[c["status"]]) for c in raw["calls"]),
                             bool(raw["interrupted"]))
