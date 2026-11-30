"""What started a turn nobody's message started, or a change she made in one: the record that did, by kind and id."""

from dataclasses import dataclass
from typing import Literal, get_args

CauseKind = Literal["wake", "reminder", "open_errand", "standing_errand", "errand", "watch", "bench", "turn"]
"""What started the turn a change was made in, each naming the record its `Cause.id` is: `wake`, a household event's
wake (a `wakes` row); `reminder`, `open_errand` and `standing_errand`, an occurrence of a reminder, of a check of an
errand or of a round of a standing errand (the wake id `/api/work` lists it by); `errand`, the run of a one-shot errand
(the errand's id); `watch`, a watch's wake (the watch's
id); `bench`, a bench's reaction to what its owner did (the bench's id); `turn`, the person's own turn that read
outside words (its turn id)."""


@dataclass(frozen=True)
class Cause:
    """Why she made a change no one asked for in that turn: the `kind` of record and its `id`."""

    kind: CauseKind
    id: int


def cause_of(kind: str | None, id_: int | None) -> Cause | None:
    """The stored fields as a `Cause`; None when none is stored, or a kind this release does not know."""
    for known in get_args(CauseKind):
        if known == kind and id_ is not None:
            return Cause(known, id_)
    return None
