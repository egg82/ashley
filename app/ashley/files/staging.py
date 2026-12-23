"""A file arriving in chunks, held in the pod no more than a part at a time: the parts it fills are kept in one site's
store (`ObjectStore.put_one`), so a site that is down slows no part, under their own prefix until the file's hash, and so its key, is known. A staged part is scratch: `staged` deletes
its file's parts when it ends, and the sweep deletes by age what a pod or a store that failed left behind
(`sweep.expire_staged`)."""

import hashlib
import logging
import uuid
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager

from .. import logs, services
from .config import FilesConfig
from .sniff import Sniffer, Verdict
from .store import ObjectStore, StoreUnavailable, chunks

log = logging.getLogger("ashley.files")
PREFIX = "staged/"
PART = 4 * 1024 * 1024


class Staged:
    """The file so far. A file of at most `PART` bytes never leaves the pod."""

    def __init__(self, household_id: int, config: FilesConfig) -> None:
        self._prefix = f"{PREFIX}{household_id}/{uuid.uuid4().hex}/"
        self._sniffer = Sniffer(config)
        self._hash = hashlib.sha256()
        self._last = bytearray()
        self._site: ObjectStore | None = None
        self.parts: list[str] = []
        self.size = 0

    @property
    def sha256(self) -> str:
        return self._hash.hexdigest()

    async def add(self, chunk: bytes) -> None:
        """Take the file's next bytes. Raises StoreUnavailable when a full part could not be staged."""
        for at in range(0, len(chunk), PART):
            await self._add(chunk[at:at + PART])

    async def _add(self, chunk: bytes) -> None:
        self._sniffer.feed(chunk)
        self._hash.update(chunk)
        self.size += len(chunk)
        room = PART - len(self._last)
        self._last += chunk[:room]
        if len(chunk) > room:
            await self._stage()
            self._last += chunk[room:]

    async def _stage(self) -> None:
        key = f"{self._prefix}{len(self.parts):05d}"
        data = bytes(self._last)
        self._last.clear()
        if self._site is None:
            self._site = await services.get(ObjectStore).put_one(key, data)
            self.parts.append(key)
        else:
            self.parts.append(key)
            await self._site.put(key, data)

    async def drop(self) -> int:
        """Delete the staged parts, up to the first the store does not answer for; returns how many are left."""
        for gone, key in enumerate(self.parts):
            try:
                await self._staging().delete(key)
            except StoreUnavailable:
                return len(self.parts) - gone
        return 0

    def _staging(self) -> ObjectStore:
        assert self._site is not None
        return self._site

    async def verdict(self, declared: str) -> Verdict:
        """What the whole file is, as `sniff` judges it. Raises StoreUnavailable."""
        directory = self._sniffer.directory()
        if directory is not None:
            async for chunk in self._read(*directory):
                self._sniffer.feed_directory(chunk)
        return self._sniffer.verdict(declared)

    async def keep(self, key: str) -> int:
        """Keep the whole file under `key`, as `ObjectStore.put` does. Raises StoreUnavailable."""
        store = services.get(ObjectStore)
        if not self.parts:
            return await store.put(key, bytes(self._last))
        return await store.put_stream(key, lambda: self._read(0, self.size), self.size, self.sha256)

    async def _read(self, first: int, stop: int) -> AsyncIterator[bytes]:
        """The bytes from `first` up to `stop`. Raises StoreUnavailable, also when a part is gone."""
        for index in range(first // PART, len(self.parts) + 1):
            start = index * PART
            if start >= stop:
                return
            part = await self._part(index)
            async for chunk in chunks(part[max(0, first - start):stop - start]):
                yield chunk

    async def _part(self, index: int) -> bytes:
        if index == len(self.parts):
            return bytes(self._last)
        data = await self._staging().get(self.parts[index])
        if data is None or len(data) != PART:
            raise StoreUnavailable("a staged part is gone")
        return data


@asynccontextmanager
async def staged(household_id: int, config: FilesConfig) -> AsyncGenerator[Staged]:
    """An empty file to fill, whose parts are deleted on exit, however it ends. A part that could not be is left to the
    sweep and logged as `files.staged_left` with the household and the count."""
    file = Staged(household_id, config)
    try:
        yield file
    finally:
        left = await file.drop()
        if left:
            logs.warning(log, "files.staged_left", household=household_id, parts=left)
