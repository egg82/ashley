"""The Tidy service (`ashley.services`): what a cheap model pointed at in a bench's text pieces, kept for her to verify.
A finding names a passage by its exact quote and says how it is wrong; it is a pointer, never a verdict, and she is the
one who acts on it (an ordinary edit) or dismisses it. The record is in Postgres, so any pod of either site offers the
same findings and a pass survives neither pod nor needs to. Callers import only this module; `postgres.PostgresTidy`
implements it."""

from abc import abstractmethod
from dataclasses import dataclass
from typing import Literal, get_args

from ..services import Service

Pointing = Literal["superseded", "contradicts", "debris", "duplicate"]
"""How a passage is wrong: `superseded` (a newer passage replaces it), `contradicts` (another passage conflicts with it),
`debris` (what editing left behind: a repeated heading, an empty item, a cut-off sentence) or `duplicate` (it repeats
another passage)."""

Kind = Literal["superseded", "contradicts", "debris", "duplicate", "link"]
"""What a finding is: one of the `Pointing` kinds, or `link`, a proposal that two pieces be linked (`NewFinding.link_kind`),
made by the sweep over idle benches (`ashley.channels.link_sweep`) and made for her when the bench is next opened
(`ashley.channels.link_apply`); a pass after a turn never writes one."""

KINDS: tuple[Kind, ...] = get_args(Kind)


class TidyUnavailable(Exception):
    """The record could not be read or written."""


@dataclass(frozen=True)
class NewFinding:
    """A passage a pass pointed at: `quote`, the exact text span in piece `piece_id`; `by_piece_id`, the piece holding
    the passage it was judged against (None when that is in the same piece or there is none); `why`, a short reason. A
    `link` finding has no quote (empty): piece `piece_id` is `link_kind` of piece `by_piece_id`."""

    piece_id: int
    kind: Kind
    quote: str
    by_piece_id: int | None
    why: str
    link_kind: str | None = None


@dataclass(frozen=True)
class Finding:
    """A kept finding. `dismissed` ones stay, unseen, so the same passage is not pointed at again while it stands; a `link`
    one is `dismissed` once it has been made for her (or declined), and stays for the same reason."""

    id: int
    piece_id: int
    kind: Kind
    quote: str
    by_piece_id: int | None
    why: str
    dismissed: bool
    link_kind: str | None = None


@dataclass(frozen=True)
class LinkCandidate:
    """An open bench the link sweep may read: whose it is, and which."""

    household_id: int
    owner_id: int
    bench_id: int


class Tidy(Service):
    @classmethod
    def null(cls) -> "Tidy":
        return NullTidy()

    @abstractmethod
    async def checked(self, bench_id: int) -> dict[int, int]:
        """The piece versions the bench's last finished pass saw, by piece id; empty when none finished. Raises
        TidyUnavailable."""

    @abstractmethod
    async def begin(self, household_id: int, bench_id: int, lock_s: int) -> bool:
        """Take the bench for a pass; False when another pass took it less than `lock_s` seconds ago. A pass that never
        finishes releases itself by age. Raises TidyUnavailable."""

    @abstractmethod
    async def finish(self, household_id: int, bench_id: int, versions: dict[int, int], found: tuple[NewFinding, ...],
                     keep_s: int) -> None:
        """Record the pass as done over `versions` and release the bench: its open findings, link proposals apart, are replaced by
        `found` (a passage already dismissed is not added again), and findings older than `keep_s` seconds are deleted, dismissed
        ones too. All in one transaction. Raises TidyUnavailable."""

    @abstractmethod
    async def link_candidates(self, kinds: tuple[str, ...], min_pieces: int, unlinked_share: float, idle_s: int,
                              limit: int) -> tuple[LinkCandidate, ...]:
        """Open benches with at least `min_pieces` pieces of `kinds` on the layout, at least `unlinked_share` of them in no
        link, and no accepted command or turn in the last `idle_s` seconds, that the sweep has not proposed for since
        they were last used; the longest idle first, at most `limit`. Raises TidyUnavailable."""

    @abstractmethod
    async def propose(self, household_id: int, bench_id: int, found: tuple[NewFinding, ...]) -> None:
        """Keep the `link` findings in `found` (one already held, settled or not, is not added again) and record that the
        sweep has proposed for the bench, even with none. Raises TidyUnavailable."""

    @abstractmethod
    async def take_links(self, bench_id: int) -> tuple[Finding, ...]:
        """The bench's `link` findings not yet settled, each marked settled (`dismissed`) in the same statement, so of two
        callers at once one gets them and the other none; a settled one stays, so the sweep does not propose the same link
        again. Raises TidyUnavailable."""

    @abstractmethod
    async def return_links(self, bench_id: int, finding_ids: tuple[int, ...]) -> None:
        """Mark these `link` findings of the bench unsettled again, for a caller that could not make them. Raises
        TidyUnavailable."""

    @abstractmethod
    async def release(self, bench_id: int) -> None:
        """Release the bench without recording the pass, so the next turn's pass runs over the same changes. Raises
        TidyUnavailable."""

    @abstractmethod
    async def findings(self, bench_id: int) -> tuple[Finding, ...]:
        """Every kept finding of the bench, dismissed included, oldest first. Raises TidyUnavailable."""

    @abstractmethod
    async def dismiss(self, bench_id: int, finding_id: int) -> bool:
        """Mark the bench's finding dismissed; False when the bench has no such finding. Raises TidyUnavailable."""

    @abstractmethod
    async def clear(self, bench_id: int, finding_ids: tuple[int, ...]) -> None:
        """Delete the bench's findings with these ids. Raises TidyUnavailable."""


class NullTidy(Tidy):
    """Keeps nothing and says so: what an unwired process sees."""

    async def checked(self, bench_id: int) -> dict[int, int]:
        raise TidyUnavailable("Tidy is not wired")

    async def begin(self, household_id: int, bench_id: int, lock_s: int) -> bool:
        raise TidyUnavailable("Tidy is not wired")

    async def finish(self, household_id: int, bench_id: int, versions: dict[int, int], found: tuple[NewFinding, ...],
                     keep_s: int) -> None:
        raise TidyUnavailable("Tidy is not wired")

    async def link_candidates(self, kinds: tuple[str, ...], min_pieces: int, unlinked_share: float, idle_s: int,
                              limit: int) -> tuple[LinkCandidate, ...]:
        raise TidyUnavailable("Tidy is not wired")

    async def propose(self, household_id: int, bench_id: int, found: tuple[NewFinding, ...]) -> None:
        raise TidyUnavailable("Tidy is not wired")

    async def take_links(self, bench_id: int) -> tuple[Finding, ...]:
        raise TidyUnavailable("Tidy is not wired")

    async def return_links(self, bench_id: int, finding_ids: tuple[int, ...]) -> None:
        raise TidyUnavailable("Tidy is not wired")

    async def release(self, bench_id: int) -> None:
        raise TidyUnavailable("Tidy is not wired")

    async def findings(self, bench_id: int) -> tuple[Finding, ...]:
        return ()

    async def dismiss(self, bench_id: int, finding_id: int) -> bool:
        return False

    async def clear(self, bench_id: int, finding_ids: tuple[int, ...]) -> None:
        pass
