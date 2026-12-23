"""The object store (`ashley.services`): bytes kept under a key, outside Postgres, for what is too large to be a row
(a bench's uploaded files). The interface is neutral: a key is `/`-separated text, a value is bytes, and what holds
them (S3-compatible storage on each site's NAS, memory in a test) is the adapter's alone. Callers import this module
and ask the locator; keys and bytes are people's data and are never logged."""

import hashlib
from abc import abstractmethod
from collections.abc import AsyncIterator, Callable, Mapping
from datetime import datetime

from ..services import Service

Source = Callable[[], AsyncIterator[bytes]]
"""Opens the bytes of one value from the start, as chunks; each call opens them again."""


class StoreUnavailable(Exception):
    """The bytes could not be written or read: no store is wired, or none that holds them could be reached.
    Nothing is known to have changed. Transient."""


class ObjectStore(Service):
    @classmethod
    def null(cls) -> "ObjectStore":
        return NullStore()

    async def available(self) -> bool:
        """Whether a store holds bytes now, so a caller offers what needs one. True unless this is `NullStore`, or a
        `ConnectedStore` with none connected. Never raises."""
        return True

    @abstractmethod
    async def put(self, key: str, data: bytes) -> int:
        """Keep `data` under `key`, replacing what was there, and return how many copies now hold it (at least 1).
        Raises StoreUnavailable when no copy was written."""

    async def put_stream(self, key: str, source: Source, size: int, sha256: str) -> int:
        """As `put`, for bytes too many to hold: `source` opens them, once per copy, and they must be `size` bytes whose
        hash in hex is `sha256`. Raises StoreUnavailable when no copy was written; one whose bytes ended early, failed or
        were others is not written, and what was under `key` stays. The default holds the whole value; an adapter that can
        send it in chunks overrides it."""
        data = b"".join([chunk async for chunk in source()])
        if len(data) != size or hashlib.sha256(data).hexdigest() != sha256:
            raise StoreUnavailable("the bytes are not the ones promised")
        return await self.put(key, data)

    async def put_one(self, key: str, data: bytes) -> "ObjectStore":
        """Keep scratch that needs no second copy: write `data` under `key` at the first site that takes it, the local one
        first, and return that site's store, to read, add to and delete it by. Raises StoreUnavailable when none did; a
        site that failed may still hold it."""
        await self.put(key, data)
        return self

    @abstractmethod
    async def get(self, key: str) -> bytes | None:
        """The bytes under `key`, None when no copy holds any. Raises StoreUnavailable when none could be asked."""

    async def size(self, key: str) -> int | None:
        """How many bytes are under `key`, None when no copy holds any, without reading them. Raises
        StoreUnavailable. The default reads the whole object; an adapter that can ask for the size alone overrides it."""
        data = await self.get(key)
        return None if data is None else len(data)

    async def stream(self, key: str, first: int, last: int) -> AsyncIterator[bytes] | None:
        """The bytes `first` to `last` (inclusive, inside the object) of `key` as chunks, so a large object is never
        held whole; None when no copy holds `key`. Raises StoreUnavailable before the first chunk when none could be
        asked; a copy that fails after that ends the iteration with StoreUnavailable. The caller closes the iterator
        (`aclose`). The default reads the whole object; an adapter that can ask for a range overrides it."""
        data = await self.get(key)
        return None if data is None else chunks(data[first:last + 1])

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Remove the bytes under `key`; a key nothing holds is not an error. Raises StoreUnavailable."""

    @abstractmethod
    async def listing(self, prefix: str) -> Mapping[str, datetime]:
        """Every key that starts with `prefix`, each with when its bytes were last written (timezone-aware).
        Raises StoreUnavailable."""

    async def keys(self, prefix: str) -> frozenset[str]:
        """Every key that starts with `prefix`. Raises StoreUnavailable."""
        return frozenset(await self.listing(prefix))


CHUNK = 256 * 1024


async def chunks(data: bytes) -> AsyncIterator[bytes]:
    for at in range(0, len(data), CHUNK):
        yield data[at:at + CHUNK]


class NullStore(ObjectStore):
    """What an unwired process sees: every call raises StoreUnavailable."""

    async def available(self) -> bool:
        return False

    async def put(self, key: str, data: bytes) -> int:
        raise StoreUnavailable("no object store is wired")

    async def put_stream(self, key: str, source: Source, size: int, sha256: str) -> int:
        raise StoreUnavailable("no object store is wired")

    async def get(self, key: str) -> bytes | None:
        raise StoreUnavailable("no object store is wired")

    async def size(self, key: str) -> int | None:
        raise StoreUnavailable("no object store is wired")

    async def stream(self, key: str, first: int, last: int) -> AsyncIterator[bytes] | None:
        raise StoreUnavailable("no object store is wired")

    async def delete(self, key: str) -> None:
        raise StoreUnavailable("no object store is wired")

    async def listing(self, prefix: str) -> Mapping[str, datetime]:
        raise StoreUnavailable("no object store is wired")
