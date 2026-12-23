"""A file taken as it arrives (`ashley.files.intake.take_stream`): it is judged and stored exactly as the same bytes in
hand, on every site, while the pod holds a part of it at a time; one that is refused, cut off or fails leaves nothing
under a real key and no staged part, and what a dead pod leaves the sweep deletes by age. And `ObjectStore.put_stream`
and `put_one` on every adapter."""

import asyncio
import dataclasses
import hashlib
import io
import struct
import zipfile
from collections.abc import AsyncIterator, Callable, Generator
from datetime import UTC, datetime, timedelta

import httpx2
import pytest
from ashley import services
from ashley.connections.connections import NullConnections
from ashley.files import config as files_config, intake, staging, sweep
from ashley.files.connected_store import ConnectedStore
from ashley.files.intake import Refused, key_of, take, take_stream
from ashley.files.memory import MemoryStore
from ashley.files.mirror import MirroredStore
from ashley.files.s3 import S3Store
from ashley.files.store import NullStore, ObjectStore, StoreUnavailable, chunks
from ashley.files.store_kind import Keys
from files_support import CSV, ELF, PDF, PNG, FakeS3, sync

CONFIG = files_config.load()
PART = 1000


class Watched(MemoryStore):
    """Notes every key ever written; `full` refuses writes alone."""

    def __init__(self) -> None:
        super().__init__()
        self.wrote: list[str] = []
        self.full = False

    async def put(self, key: str, data: bytes) -> int:
        if self.full:
            raise StoreUnavailable("full")
        self.wrote.append(key)
        return await super().put(key, data)

    async def put_stream(self, key: str, source: Callable[[], AsyncIterator[bytes]], size: int, sha256: str) -> int:
        copies = await super().put_stream(key, source, size, sha256)
        self.wrote.append("streamed")
        return copies


@pytest.fixture
def sites(monkeypatch: pytest.MonkeyPatch) -> Generator[tuple[Watched, Watched]]:
    monkeypatch.setattr(staging, "PART", PART)
    pair = Watched(), Watched()
    services.register(ObjectStore, MirroredStore(list(pair)))
    yield pair
    services.unregister(ObjectStore)


async def arriving(data: bytes, size: int = 300) -> AsyncIterator[bytes]:
    for at in range(0, len(data), size):
        await asyncio.sleep(0)
        yield data[at:at + size]


def model(padding: int, member: str = "3D/3dmodel.model") -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("thumbnail.png", b"\x07" * padding)
        for n in range(60):
            z.writestr(f"extra-{n}", b"")
        z.writestr(member, b"<model/>")
    return out.getvalue()


STL = b"\0" * 80 + struct.pack("<I", 100) + b"\x01" * 5000
CASES = [(PNG + b"\0" * 5000, "image/png"), (PDF, ""), (CSV * 900, "text/csv"), (("é" * 1700).encode(), ""),
         (model(4000), ""), (model(4000, "other"), ""), (STL, "model/stl"), (PNG + b"\0" * (PART - len(PNG)), ""),
         (PNG + b"\0" * (3 * PART - len(PNG)), ""), (b"x", "text/plain")]


@pytest.mark.parametrize("chunk", [1, 300, PART, 10**6])
@pytest.mark.parametrize("case", range(len(CASES)))
def test_a_file_in_chunks_is_stored_as_the_same_bytes_in_hand_are(sites: tuple[Watched, Watched], case: int, chunk: int) -> None:
    data, said = CASES[case]
    streamed = asyncio.run(take_stream(1, arriving(data, chunk), "a.bin", said, CONFIG))
    key = key_of(1, hashlib.sha256(data).hexdigest())
    assert [s.objects for s in sites] == [{key: data}, {key: data}]
    assert streamed == asyncio.run(take(1, data, "a.bin", said, CONFIG))


@pytest.mark.parametrize("data, said, reason", [
    (b"", "", "empty"), (ELF + b"\0" * 5000, "", "type_not_allowed"), (PNG + b"\0" * 5000, "application/pdf", "type_mismatch"),
    (STL + b"\0", "", "type_not_allowed"), (b"a" * 5000 + b"\x00", "", "type_not_allowed"),
    (b"a\x00" + b"a" * 5000, "", "type_not_allowed"),
    (b"a" * 5000 + "é".encode()[:1], "", "type_not_allowed")])
def test_what_is_refused_in_hand_is_refused_in_chunks_and_leaves_nothing(sites: tuple[Watched, Watched], data: bytes, said: str, reason: str) -> None:
    for taking in (take_stream(1, arriving(data), "a", said, CONFIG), take(1, data, "a", said, CONFIG)):
        with pytest.raises(Refused) as refused:
            asyncio.run(taking)
        assert refused.value.reason == reason
    assert sites[0].objects == sites[1].objects == {}


def test_a_body_that_passes_the_limit_part_way_is_read_no_further_and_leaves_nothing(sites: tuple[Watched, Watched]) -> None:
    read = 0

    async def endless() -> AsyncIterator[bytes]:
        nonlocal read
        while True:
            read += 300
            yield b"a" * 300

    with pytest.raises(Refused) as refused:
        asyncio.run(take_stream(1, endless(), "a", "", dataclasses.replace(CONFIG, max_bytes=3000)))
    assert refused.value.reason == "too_large" and read == 3300
    assert sites[0].wrote and sites[0].objects == sites[1].objects == {}


def test_a_body_cut_off_half_way_leaves_nothing(sites: tuple[Watched, Watched]) -> None:
    async def cut() -> AsyncIterator[bytes]:
        yield PNG + b"\0" * 2500
        raise ConnectionResetError

    with pytest.raises(ConnectionResetError):
        asyncio.run(take_stream(1, cut(), "a", "", CONFIG))
    assert sites[0].wrote and sites[0].objects == sites[1].objects == {}


def test_two_uploads_of_the_same_bytes_at_once_both_end_with_the_one_file(sites: tuple[Watched, Watched]) -> None:
    data = PNG + b"\0" * 5000

    async def both() -> list[intake.Stored]:
        return list(await asyncio.gather(*(take_stream(1, arriving(data), "a", "", CONFIG) for _ in range(2))))

    first, second = asyncio.run(both())
    assert first == second
    assert sites[0].objects == sites[1].objects == {key_of(1, first.sha256): data}


def test_parts_go_to_one_site_and_a_site_that_takes_no_writes_costs_one_try(sites: tuple[Watched, Watched]) -> None:
    near, far = sites
    data = PNG + b"\0" * 5000
    near.full = True
    stored = asyncio.run(take_stream(1, arriving(data), "a", "", CONFIG))
    assert near.objects == {} and far.objects == {key_of(1, stored.sha256): data}
    near.full = False
    far.wrote.clear()
    asyncio.run(take_stream(1, arriving(data), "a", "", CONFIG))
    assert not [k for k in far.wrote if k.startswith(staging.PREFIX)] and set(near.objects) == set(far.objects)


def test_a_part_lost_or_altered_before_the_end_stores_nothing(sites: tuple[Watched, Watched]) -> None:
    near, far = sites
    for altered in (None, b"\1" * PART):

        async def spoiled() -> AsyncIterator[bytes]:
            yield PNG + b"\0" * 2500
            part = next(k for k in near.objects if k.startswith(staging.PREFIX))
            if altered is None:
                del near.objects[part]
            else:
                near.objects[part] = altered
            yield b"\0"

        with pytest.raises(StoreUnavailable):
            asyncio.run(take_stream(1, spoiled(), "a", "", CONFIG))
        assert near.objects == far.objects == {}


def test_parts_a_store_that_went_down_kept_are_logged_and_swept_by_age(sites: tuple[Watched, Watched], caplog: pytest.LogCaptureFixture) -> None:
    near, far = sites

    async def store_dies() -> AsyncIterator[bytes]:
        yield PNG + b"\0" * 2500
        near.down = True
        yield b"\0" * 1000

    with caplog.at_level("INFO"), pytest.raises(StoreUnavailable):
        asyncio.run(take_stream(1, store_dies(), "a", "", CONFIG))
    near.down = False
    assert len(near.objects) == 2 and all(k.startswith(staging.PREFIX) for k in near.objects) and far.objects == {}
    (left,) = [getattr(r, "fields") for r in caplog.records if r.getMessage() == "files.staged_left"]
    assert left == {"household": 1, "parts": 3}
    bench = key_of(1, "c" * 64)
    near.objects[bench] = b"x"
    near.written[bench] = datetime(2020, 1, 1, tzinfo=UTC)
    now = datetime.now(UTC)

    def swept(after_s: int) -> int | None:
        return asyncio.run(sweep.expire_staged(MirroredStore([near, far]), CONFIG, lambda: now + timedelta(seconds=after_s)))

    assert swept(CONFIG.kept_ttl_s - 60) == 0 and len(near.objects) == 3
    assert swept(CONFIG.kept_ttl_s + 60) == 2 and set(near.objects) == {bench}


def test_the_sweep_singleton_clears_what_a_dead_pod_staged() -> None:
    store = MemoryStore()
    store.objects["staged/1/x/00000"] = b"x"
    store.written["staged/1/x/00000"] = datetime(2020, 1, 1, tzinfo=UTC)

    async def stop(seconds: float) -> None:
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(sweep.run(store, {}, NoneHeld(), CONFIG, sleep=stop))
    assert store.objects == {}


class NoneHeld:
    async def load(self) -> frozenset[str]:
        return frozenset()

    async def save(self, keys: frozenset[str]) -> None:
        raise AssertionError("nothing was judged")

    def holding(self, key: str) -> "NoHold":
        return NoHold()


class NoHold:
    async def __aenter__(self) -> bool:
        return False

    async def __aexit__(self, *_: object) -> None:
        return None


DATA = bytes(range(256)) * 4096
SHA = hashlib.sha256(DATA).hexdigest()


def s3(fake: FakeS3) -> S3Store:
    return S3Store("http://nas.test", fake.bucket, "k", "s", httpx2.AsyncClient(transport=fake.transport()))


def connected(fake: FakeS3) -> ConnectedStore:
    keys = Keys("http://nas.test", fake.bucket, "k", "s")
    return ConnectedStore(NullConnections, keys, httpx2.AsyncClient(transport=fake.transport()))


def adapters() -> list[tuple[str, ObjectStore, Callable[[], dict[str, bytes]]]]:
    memory, far = MemoryStore(), MemoryStore()
    fake, behind = FakeS3(), FakeS3()
    return [("memory", memory, lambda: memory.objects), ("s3", s3(fake), lambda: fake.objects),
            ("connected", connected(behind), lambda: behind.objects),
            ("mirror", MirroredStore([MemoryStore(), far]), lambda: far.objects)]


@pytest.mark.parametrize("index", range(4), ids=[name for name, _, _ in adapters()])
def test_every_adapter_keeps_a_streamed_value_whole_or_not_at_all(index: int) -> None:
    _, store, held = adapters()[index]

    async def breaks() -> AsyncIterator[bytes]:
        yield DATA[:5]
        raise StoreUnavailable("gone")

    async def check() -> None:
        for source, size, sha in ((lambda: chunks(DATA[:-1]), len(DATA), SHA), (lambda: chunks(DATA), len(DATA), "0" * 64),
                                  (breaks, len(DATA), SHA)):
            with pytest.raises(StoreUnavailable):
                await store.put_stream("bench/1/k", source, size, sha)
            assert held() == {}
        copies = await store.put_stream("bench/1/k", lambda: chunks(DATA), len(DATA), SHA)
        assert held() == {"bench/1/k": DATA} and copies == (2 if isinstance(store, MirroredStore) else 1)
        site = await store.put_one("staged/1/x", b"part")
        assert await site.get("staged/1/x") == b"part"

    asyncio.run(check())


@sync
async def test_a_mirror_counts_the_sites_that_took_a_streamed_value_and_fails_only_with_none() -> None:
    near, far = MemoryStore(), MemoryStore()
    near.down = True
    mirror = MirroredStore([near, far])
    assert await mirror.put_stream("k", lambda: chunks(DATA), len(DATA), SHA) == 1 and far.objects == {"k": DATA}
    assert await mirror.put_one("s", b"x") is far
    far.down = True
    for write in (mirror.put_stream("k", lambda: chunks(DATA), len(DATA), SHA), mirror.put_one("s", b"x")):
        with pytest.raises(StoreUnavailable):
            await write
    for write in (NullStore().put_stream("k", lambda: chunks(DATA), len(DATA), SHA), NullStore().put_one("s", b"x")):
        with pytest.raises(StoreUnavailable):
            await write


@pytest.mark.parametrize("sent", [DATA[:-1], DATA + b"x"])
def test_s3_never_ends_a_request_whose_bytes_are_not_the_length_it_gave(sent: bytes) -> None:
    fake = FakeS3()
    with pytest.raises(StoreUnavailable):
        asyncio.run(s3(fake).put_stream("bench/1/k", lambda: chunks(sent), len(DATA), SHA))
    assert fake.signed == fake.unsigned == 0


def mirrored(fake: FakeS3) -> MirroredStore:
    return MirroredStore([s3(fake)])


@pytest.mark.parametrize("wrap", [s3, connected, mirrored], ids=["s3", "connected", "mirror"])
def test_a_streamed_value_reaches_the_server_in_chunks_with_its_length_and_hash(wrap: Callable[[FakeS3], ObjectStore], monkeypatch: pytest.MonkeyPatch) -> None:
    async def whole(self: ObjectStore, key: str, data: bytes) -> int:
        raise AssertionError("the value was held whole")

    monkeypatch.setattr(S3Store, "put", whole)
    fake = FakeS3()
    assert asyncio.run(wrap(fake).put_stream("bench/1/k", lambda: chunks(DATA), len(DATA), SHA)) == 1
    assert fake.objects == {"bench/1/k": DATA} and (fake.signed, fake.unsigned) == (1, 0)
