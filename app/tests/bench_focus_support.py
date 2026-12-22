"""Fakes for working at a bench by voice: a recording `VoiceFocus`, and a workshop whose person has open and closed
benches and can reopen one."""

from dataclasses import dataclass, field, replace

from ashley.workshop.model import Bench, Owner
from ashley.workshop.voice_focus import VoiceFocus, VoiceFocusUnavailable
from ashley.workshop.workshop import BenchNotFound, BenchView
from bench_tools_support import EPOCH, FakeWorkshop


@dataclass
class FakeFocus(VoiceFocus):
    """`at` is each owner's focus; `held`, `put` and `ended` record the calls; every call raises while `down`."""

    at: dict[Owner, int] = field(default_factory=dict[Owner, int])
    down: bool = False
    asked: list[Owner] = field(default_factory=list[Owner])
    put: list[tuple[Owner, int]] = field(default_factory=list[tuple[Owner, int]])
    ended: list[Owner] = field(default_factory=list[Owner])

    async def held(self, owner: Owner) -> int | None:
        self.asked.append(owner)
        if self.down:
            raise VoiceFocusUnavailable()
        return self.at.get(owner)

    async def hold(self, owner: Owner, bench_id: int) -> bool:
        if self.down:
            raise VoiceFocusUnavailable()
        self.put.append((owner, bench_id))
        self.at[owner] = bench_id
        return True

    async def end(self, owner: Owner) -> bool:
        if self.down:
            raise VoiceFocusUnavailable()
        self.ended.append(owner)
        return self.at.pop(owner, None) is not None


@dataclass
class Benches(FakeWorkshop):
    """The asking owner's benches: `open_ids` open, `closed_ids` closed, `unlisted_ids` open and off both lists (a chat's
    own), each titled by `titles`; `reopen` moves a closed one to the open ones and records it."""

    open_ids: list[int] = field(default_factory=lambda: [4])
    closed_ids: list[int] = field(default_factory=lambda: [6])
    titles: dict[int, str] = field(default_factory=lambda: {4: "Light show", 6: "Porch lamp", 9: "Alana comes home"})
    reopened: list[int] = field(default_factory=list[int])
    unlisted_ids: list[int] = field(default_factory=list[int])

    def _bench(self, owner: Owner, bench_id: int, closed: bool) -> Bench:
        return Bench(bench_id, owner.household_id, owner.person_id, self.titles.get(bench_id, "B"), EPOCH,
                     EPOCH if closed else None)

    async def open_benches(self, owner: Owner) -> list[Bench]:
        return [self._bench(owner, b, False) for b in self.open_ids]

    async def closed_benches(self, owner: Owner) -> list[Bench]:
        return [self._bench(owner, b, True) for b in self.closed_ids]

    async def read(self, owner: Owner, bench_id: int) -> BenchView:
        if bench_id not in (*self.open_ids, *self.closed_ids, *self.unlisted_ids):
            raise BenchNotFound(bench_id)
        return replace(await super().read(owner, bench_id), bench=self._bench(owner, bench_id, bench_id in self.closed_ids))

    async def reopen(self, owner: Owner, bench_id: int) -> Bench:
        self.reopened.append(bench_id)
        self.closed_ids.remove(bench_id)
        self.open_ids.insert(0, bench_id)
        return self._bench(owner, bench_id, False)
