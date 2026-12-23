"""The sweep singleton: every `sweep_interval_s`, under the etcd lease, delete from each site's store (the one store, when there is one site) the bytes nothing
names, under each prefix it is given a reader of names for (`bench/`: a bench's files; `look/`: her looks' pictures).
Each prefix is listed first and its names read after, so a row committed during the pass is seen.

A key is deleted only when it is unreferenced, was last written at least `sweep_grace_s` ago on every site that holds
it (bytes not yet named are younger), and the pass before found it unreferenced and old enough too (`Candidates`, kept in
Postgres since the next pass may run on another pod). A writer that stores a key again takes it out of the candidates
first (`looks.looks.Looks.storing`), so bytes written during a pass are not deleted by it. A site that cannot be listed or deleted
from is skipped for the pass and the others go on. A prefix whose names cannot be read has nothing deleted and keeps its
candidates, and the other prefixes are swept.

Kept files (`kept`) and the parts of an unfinished upload (`staging`), each under their own prefix, are swept by the same
singleton after each pass, by age alone (`expire_kept`, `expire_staged`): each site's copy goes once the newest copy on
any site is `kept_ttl_s` old, and not before, so at the first pass after that. Nothing names one, so no reference is read
and no second pass is waited for. Keys and bytes are people's data: logs carry only counts."""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Mapping
from contextlib import AbstractAsyncContextManager, nullcontext
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

from .. import logs
from .config import FilesConfig
from .connected_store import ConnectedStore
from .kept import PREFIX as KEPT_PREFIX
from .mirror import MirroredStore
from .staging import PREFIX as STAGED_PREFIX
from .store import ObjectStore, StoreUnavailable

log = logging.getLogger("ashley.files")
NAME = "files-sweep"
Referenced = Callable[[], Awaitable[frozenset[str]]]
Holding = Callable[[str], AbstractAsyncContextManager[bool]]


class Candidates(Protocol):
    async def load(self) -> frozenset[str]:
        """The keys the previous pass found unreferenced and old enough."""
        ...

    async def save(self, keys: frozenset[str]) -> None:
        """Make `keys` the candidates for the next pass."""
        ...

    def holding(self, key: str) -> AbstractAsyncContextManager[bool]:
        """Whether `key` is still a candidate; while it is held, a writer taking it out of the candidates waits."""
        ...


@dataclass(frozen=True)
class Swept:
    """What one pass found under the prefixes it could judge: keys listed (across sites), unreferenced, and copies
    deleted (one per site)."""

    seen: int
    unreferenced: int
    deleted: int


def _sites(store: ObjectStore) -> tuple[ObjectStore, ...]:
    """The stores one pass visits: each site's of a mirror, otherwise the store itself."""
    return store.stores if isinstance(store, MirroredStore) else (store,)


async def _listed(stores: tuple[ObjectStore, ...], prefix: str) -> dict[int, Mapping[str, datetime]]:
    """Each site's listing; a site that cannot be listed is logged and left out."""
    found: dict[int, Mapping[str, datetime]] = {}
    for index, store in enumerate(stores):
        try:
            found[index] = await store.listing(prefix)
        except StoreUnavailable:
            logs.error(log, "files.sweep_list_failed", exc=True, store=index)
    return found


def _newest(listings: Mapping[int, Mapping[str, datetime]]) -> dict[str, datetime]:
    newest: dict[str, datetime] = {}
    for found in listings.values():
        for key, at in found.items():
            newest[key] = max(at, newest.get(key, at))
    return newest


def _old_unreferenced(newest: Mapping[str, datetime], named: frozenset[str], cutoff: datetime) -> frozenset[str]:
    return frozenset(key for key, at in newest.items() if key not in named and at <= cutoff)


async def _delete_from(index: int, store: ObjectStore, keys: list[str],
                       holding: Holding = lambda key: nullcontext(True)) -> frozenset[str]:
    """The keys deleted from one site, of those `holding` still allows; it stops at the first failure, which is logged."""
    done: set[str] = set()
    for key in keys:
        async with holding(key) as still:
            if not still:
                continue
            try:
                await store.delete(key)
            except StoreUnavailable:
                logs.error(log, "files.sweep_delete_failed", exc=True, store=index)
                break
        done.add(key)
    return frozenset(done)


async def _sweep_prefix(stores: tuple[ObjectStore, ...], prefix: str, referenced: Referenced,
                        candidates: Candidates, before: frozenset[str], config: FilesConfig,
                        now: datetime) -> tuple[Swept, frozenset[str]] | None:
    """One prefix judged against the candidates `before`: what was found, and its candidates for the next pass. None
    when no site could be listed."""
    started = time.monotonic()
    listings = await _listed(stores, prefix)
    if not listings:
        return None
    named = await referenced()
    newest = _newest(listings)
    eligible = _old_unreferenced(newest, named, now - timedelta(seconds=config.sweep_grace_s))
    condemned = eligible & before
    survivors = set(eligible - condemned)
    deleted = 0
    for index, found in sorted(listings.items()):
        site_started = time.monotonic()
        gone = await _delete_from(index, stores[index], sorted(condemned & found.keys()), candidates.holding)
        deleted += len(gone)
        survivors |= condemned & found.keys() - gone
        logs.info(log, "files.sweep_store", prefix=prefix.rstrip("/"), store=index, seen=len(found),
                  unreferenced=len(found.keys() - named), deleted=len(gone),
                  ms=int((time.monotonic() - site_started) * 1000))
    swept = Swept(len(newest), len(newest.keys() - named), deleted)
    logs.info(log, "files.swept", prefix=prefix.rstrip("/"), seen=swept.seen, unreferenced=swept.unreferenced,
              deleted=swept.deleted, ms=int((time.monotonic() - started) * 1000))
    return swept, frozenset(survivors)


async def _pass(store: ObjectStore, referenced: Mapping[str, Referenced], candidates: Candidates, config: FilesConfig,
                now: datetime) -> Swept | None:
    stores = _sites(store)
    before = await candidates.load()
    judged: list[Swept] = []
    keep: set[str] = set()
    for prefix, names in referenced.items():
        started = time.monotonic()
        try:
            found = await _sweep_prefix(stores, prefix, names, candidates, before, config, now)
        except Exception:
            logs.error(log, "files.sweep_failed", exc=True, prefix=prefix.rstrip("/"),
                       ms=int((time.monotonic() - started) * 1000))
            found = None
        if found is None:
            keep |= {key for key in before if key.startswith(prefix)}
            continue
        judged.append(found[0])
        keep |= found[1]
    if not judged:
        return None
    await candidates.save(frozenset(keep))
    return Swept(sum(s.seen for s in judged), sum(s.unreferenced for s in judged), sum(s.deleted for s in judged))


async def expire_kept(store: ObjectStore, config: FilesConfig,
                      clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> int | None:
    """Delete from every site the kept files whose newest copy was written at least `kept_ttl_s` ago; returns the
    copies deleted, None when no store is connected or the pass failed (logged `files.kept_sweep_failed` with its
    frames). A site that cannot be listed or deleted from is logged and skipped. Logs `files.kept_swept` with the
    counts and duration."""
    return await _expire(store, KEPT_PREFIX, "kept", config, clock)


async def expire_staged(store: ObjectStore, config: FilesConfig,
                        clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> int | None:
    """As `expire_kept`, for the parts an upload that did not end left behind; an upload still arriving is younger. Logs
    `files.staged_swept` and `files.staged_sweep_failed`."""
    return await _expire(store, STAGED_PREFIX, "staged", config, clock)


async def _expire(store: ObjectStore, prefix: str, what: str, config: FilesConfig,
                  clock: Callable[[], datetime]) -> int | None:
    started = time.monotonic()
    try:
        store = await store.current() if isinstance(store, ConnectedStore) else store
    except StoreUnavailable:
        return None
    try:
        stores = _sites(store)
        listings = await _listed(stores, prefix)
        newest = _newest(listings)
        expired = frozenset(key for key, at in newest.items() if at <= clock() - timedelta(seconds=config.kept_ttl_s))
        deleted = 0
        for index, found in sorted(listings.items()):
            deleted += len(await _delete_from(index, stores[index], sorted(expired & found.keys())))
    except Exception:
        logs.error(log, f"files.{what}_sweep_failed", exc=True, ms=int((time.monotonic() - started) * 1000))
        return None
    logs.info(log, f"files.{what}_swept", seen=len(newest), expired=len(expired), deleted=deleted,
              ms=int((time.monotonic() - started) * 1000))
    return deleted


async def run_once(store: ObjectStore, referenced: Mapping[str, Referenced], candidates: Candidates,
                   config: FilesConfig, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> Swept | None:
    """One pass over the prefixes of `referenced`, each with its own reader of the keys named under it; None when no
    prefix could be judged or the candidates could not be read or kept (a failure is logged with its frames). Logs
    `files.sweep_started`, per prefix one `files.sweep_store` per site and `files.swept`; `files.sweep_skipped` when no
    store is connected."""
    started = time.monotonic()
    try:
        store = await store.current() if isinstance(store, ConnectedStore) else store
    except StoreUnavailable:
        logs.info(log, "files.sweep_skipped")
        return None
    logs.info(log, "files.sweep_started")
    try:
        return await _pass(store, referenced, candidates, config, clock())
    except Exception:
        logs.error(log, "files.sweep_failed", exc=True, ms=int((time.monotonic() - started) * 1000))
        return None


async def run(store: ObjectStore, referenced: Mapping[str, Referenced], candidates: Candidates, config: FilesConfig,
              sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> None:
    """Pass, expire the kept files and the staged parts, wait, repeat, until cancelled."""
    while True:
        await run_once(store, referenced, candidates, config)
        await expire_kept(store, config)
        await expire_staged(store, config)
        await sleep(config.sweep_interval_s)
