"""Keeping a read's full records for her code (`files.kept`): a tool whose answer shortens what it read hands its whole
records to `keep`, which stores them as JSON lines in the household's object store and gives the tool what to put in
its answer, a handle and the file's shape. `run_code` turns a handle back into a run input with `claimed`. Records,
handles and keys are people's data and are never logged: `kept.stored` carries rows and bytes, `kept.refused` the
reason, `kept.unavailable` the kind of failure."""

import hashlib
import json
import logging
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Literal

from .. import logs, services
from ..connections.deployment_secrets import DeploymentSecrets
from ..files import config as files_config, kept
from ..files.config import FilesConfig
from ..files.store import ObjectStore, StoreUnavailable
from ..runs.model import InputFile

log = logging.getLogger("ashley.tools")
CONFIG = files_config.load()
Record = Mapping[str, object]
Refusal = kept.Refusal | Literal["gone", "unavailable"]


def lines(records: Sequence[Record]) -> bytes:
    """`records` as JSON lines, one compact object per line, values JSON cannot hold as their text."""
    return b"".join(json.dumps(r, separators=(",", ":"), ensure_ascii=False, default=str).encode() + b"\n"
                    for r in records)


def flat(record: Record) -> dict[str, object]:
    """`record` with each object value spread into `key.inner` keys, one level deep, so the names `fields_of` lists are
    the keys a script reads."""
    out: dict[str, object] = {}
    for name, value in record.items():
        loose: Any = value
        if isinstance(value, Mapping):
            out |= {f"{name}.{inner}": v for inner, v in dict[object, object](loose).items()}
        else:
            out[name] = value
    return out


def fields_of(records: Sequence[Record]) -> list[str]:
    """Every key the flattened records hold, sorted."""
    return sorted({name for record in records for name in flat(record)})


async def keep(household_id: int, records: Sequence[Record], outside: bool = False,
               config: FilesConfig = CONFIG, clock: Callable[[], float] = time.time) -> dict[str, object] | None:
    """Store `records` for `household_id` and return what the answer carries, `{"kept": handle, "rows": n, "fields":
    [...]}`; the handle lasts `kept_ttl_s`. `outside` says the records can carry text written outside the household,
    which taints a run that reads them. None, and the answer carries nothing, when there are no records, no link key,
    or no store took them. Never raises for the store."""
    key = services.get(DeploymentSecrets).link_key().encode()
    if not records or not key:
        return None
    started = time.monotonic()
    now = int(clock())
    data = lines([flat(r) for r in records])
    sha = hashlib.sha256(data).hexdigest()
    try:
        copies = await services.get(ObjectStore).put(kept.key_of(household_id, sha), data)
    except StoreUnavailable:
        logs.warning(log, "kept.unavailable", household=household_id, kind="store")
        return None
    logs.info(log, "kept.stored", household=household_id, rows=len(records), bytes=len(data), copies=copies,
              ms=int((time.monotonic() - started) * 1000))
    handle = kept.mint(key, kept.Claim(household_id, sha, outside, now + config.kept_ttl_s))
    return {"kept": handle, "rows": len(records), "fields": fields_of(records)}


async def claimed(household_id: int, handle: str,
                  clock: Callable[[], float] = time.time) -> tuple[InputFile, bool] | Refusal:
    """The run input `handle` names for `household_id`, with whether it can carry outside text; or why not:
    `kept.Refusal`, `gone` (the store no longer holds it) or `unavailable` (the store could not be asked)."""
    key = services.get(DeploymentSecrets).link_key().encode()
    claim = kept.check(key, handle, household_id, clock()) if key else "invalid"
    if isinstance(claim, str):
        return _refused(household_id, claim)
    try:
        size = await services.get(ObjectStore).size(kept.key_of(household_id, claim.sha256))
    except StoreUnavailable:
        return _refused(household_id, "unavailable")
    if size is None:
        return _refused(household_id, "gone")
    return InputFile(household_id, claim.sha256, size, kept=True), claim.outside


def _refused(household_id: int, reason: Refusal) -> Refusal:
    logs.info(log, "kept.refused", household=household_id, reason=reason)
    return reason

