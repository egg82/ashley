"""Stand-ins for the bench watch's tests: cameras serving pictures drawn here, a workshop whose open benches are set, a
watches store that keeps what it is asked to arm and disarm, and the watch a bench watch is."""

import io
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta

from ashley import services
from ashley.cameras.cameras import Cameras, NullCameras
from ashley.cameras.model import Camera, NoSuchCamera, Roster, Still
from ashley.watches.diff import Items
from ashley.watches.model import Arm, Armed, Watch
from ashley.watches.watches import Watches
from ashley.workshop.model import Bench, Owner
from ashley.workshop.workshop import NullWorkshop, Workshop
from PIL import Image
from watch_job_support import FakeWatches
from watch_job_support import watch as a_watch

NOW = datetime(2026, 12, 1, 18, tzinfo=UTC)
CAM = "webcam.3_0"
BENCH = 5
QUARTER = (0, 0, 40, 30)
"""A block over the top left quarter of an 80 by 60 picture: a hand reaching into the frame."""


def picture(block: tuple[int, int, int, int] | None = None, shade: int = 90) -> bytes:
    """An 80 by 60 grey JPEG of `shade`, with a white `block` when given."""
    made = Image.new("RGB", (80, 60), (shade, shade, shade))
    if block is not None:
        made.paste((250, 250, 250), block)
    out = io.BytesIO()
    made.save(out, "JPEG", quality=90)
    return out.getvalue()


@dataclass
class FakeCameras(NullCameras):
    """Serves `stills` for the cameras `titles` lists, the ones she may look through; any other is `NoSuchCamera`."""

    stills: dict[str, bytes] = field(default_factory=dict[str, bytes])
    titles: dict[str, str] = field(default_factory=dict[str, str])
    looks: list[str] = field(default_factory=list[str])

    async def connected(self, household_id: int) -> bool:
        return bool(self.titles)

    async def roster(self, household_id: int) -> Roster:
        return Roster(tuple(Camera(i, t, "herdr", 3) for i, t in self.titles.items()), ())

    async def look(self, household_id: int, camera_id: str) -> Still:
        self.looks.append(camera_id)
        if camera_id not in self.titles:
            raise NoSuchCamera
        return Still(self.stills[camera_id], "image/jpeg", None)


@dataclass
class FakeBenches(NullWorkshop):
    """The person's open benches are `open_ids`."""

    open_ids: set[int] = field(default_factory=set[int])

    async def open_benches(self, owner: Owner) -> list[Bench]:
        return [Bench(b, owner.household_id, owner.person_id, "B", NOW, None) for b in sorted(self.open_ids)]


@dataclass
class Keeping(FakeWatches):
    """Keeps each `arm` in `armed` and each `disarm` in `disarmed`; `live` answers `alive`."""

    armed: list[Arm] = field(default_factory=list[Arm])
    disarmed: list[tuple[str, str]] = field(default_factory=list[tuple[str, str]])
    alive: tuple[Watch, ...] = ()

    async def arm(self, arm: Arm) -> Armed:
        self.armed.append(arm)
        return Armed(len(self.armed), True)

    async def disarm(self, household_id: int, person_id: int, kind: str, target: str) -> bool:
        self.disarmed.append((kind, target))
        return any(w.kind == kind and w.target == target for w in self.alive)

    async def live(self, household_id: int, person_id: int) -> tuple[Watch, ...]:
        return self.alive


@contextmanager
def wired(cameras: Cameras, benches: Workshop, store: Watches | None = None) -> Iterator[None]:
    """`cameras`, `benches` and `store` registered for the block."""
    pairs: list[tuple[type, object]] = [(Cameras, cameras), (Workshop, benches)]
    if store is not None:
        pairs.append((Watches, store))
    for interface, impl in pairs:
        services.register(interface, impl)
    try:
        yield
    finally:
        for interface, _ in pairs:
            services.unregister(interface)


def bench_watch(target: str, baseline: Items | None = None, *, armed_s: float = 0, woke_s: float | None = None,
                watch_id: int = 1) -> Watch:
    """A bench watch on bench `BENCH`, armed `armed_s` after `NOW` and last woken `woke_s` after it (None: never)."""
    from ashley.watches.config import CONFIG

    kind = CONFIG.kinds["bench_watch"]
    made = a_watch(watch_id, baseline, kind="bench_watch", target=target, when=kind.when, until=kind.handoff_until)
    return replace(made, bench_id=BENCH, track=kind.track, armed_at=NOW + timedelta(seconds=armed_s),
                   last_woke_at=None if woke_s is None else NOW + timedelta(seconds=woke_s))
