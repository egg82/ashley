"""`run_code`'s `inputs`: kept files (`tools.kept`) named by their handles, each checked (signature, household, not
expired, still in the store) and handed to the run read-only as `inputs/<n>.jsonl`, n its place in the list from 1.
`max_inputs` is data, `run_inputs.json` beside this module."""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from ..runs.loose import as_list, as_object
from ..runs.model import InputFile
from . import kept
from .bench_args import BadArguments

FILE = Path(__file__).with_name("run_inputs.json")


def _max_inputs() -> int:
    raw = as_object(json.loads(FILE.read_text())) or {}
    value = raw.get("max_inputs")
    if type(value) is not int or value < 1 or set(raw) != {"max_inputs"}:
        raise ValueError("run_inputs.json is exactly a positive integer max_inputs")
    return value


MAX_INPUTS = _max_inputs()
HINTS: dict[str, str] = {
    "invalid": "it is not a handle a read gave; pass the kept value exactly as the read gave it",
    "expired": "it has expired; read again to keep the records again",
    "not_yours": "it was not kept for this household",
    "gone": "its file is no longer kept; read again to keep the records again",
    "unavailable": "kept files cannot be reached right now",
}


@dataclass(frozen=True)
class Inputs:
    """The files a run starts with by name, their paths in the list's order, and whether any can carry outside text."""

    files: Mapping[str, InputFile] = field(default_factory=dict[str, InputFile])
    paths: tuple[str, ...] = ()
    outside: bool = False


class Refused(Exception):
    """An input cannot be handed over: `reason` is a `tools.kept.Refusal` or `too_large`; nothing runs."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


def handles_of(arguments: Mapping[str, object]) -> tuple[str, ...]:
    """The `inputs` argument: absent, or a list of at most `MAX_INPUTS` non-empty strings. Raises BadArguments."""
    raw = as_list(arguments.get("inputs", []))
    if raw is None or len(raw) > MAX_INPUTS:
        raise BadArguments(f"inputs is a list of at most {MAX_INPUTS} kept handles")
    handles = tuple(str(h) for h in raw if isinstance(h, str) and h)
    if len(handles) != len(raw):
        raise BadArguments("each of inputs is a kept handle as a read gave it")
    return handles


async def resolved(household_id: int, handles: tuple[str, ...], budget: int) -> Inputs:
    """The inputs `handles` name for `household_id`, at most `budget` bytes together. Raises Refused for the first that
    cannot be handed over."""
    files: dict[str, InputFile] = {}
    outside = False
    for place, handle in enumerate(handles, 1):
        got = await kept.claimed(household_id, handle)
        if isinstance(got, str):
            raise Refused(got, f"inputs[{place - 1}]: {HINTS[got]}; nothing ran")
        files[f"{place}.jsonl"], tainted = got
        outside = outside or tainted
    total = sum(f.size for f in files.values())
    if total > budget:
        raise Refused("too_large", f"the inputs are {total} bytes together, more than a run takes ({budget}); nothing ran")
    return Inputs(files, tuple(f"inputs/{name}" for name in files), outside)
