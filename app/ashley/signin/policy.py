"""Sign-in's lifetimes, as data in `signin.json` beside this module, validated when loaded.

A session lasts at most `session_days` from sign-in and ends sooner when unused for `idle_days`; its last use is
written at most every `touch_minutes`, so a run of requests costs one write. A sign-in in flight must come back within
`pending_minutes`, and at most `max_pending` may be in flight at once, which bounds what an anonymous flood of
sign-in starts can store. An account refused for want of a mapping is listed for the admin for
`unmapped_retention_days` after its last try. A person removed from their household can be put back for
`removed_keep_days` (`ashley.people.removal`). The job that erases the ones past it (`ashley.people.erase_job`) looks
every `erase_tick_s`, and warns of an erasure unfinished for longer than `erase_warn_after_s`: two days, twice the
length of a shadow run (`ashley/workshop/shadow.json`), which is the wait to be expected. A person's screen may make her act (`Sessions.allow`) `press_max` times in each
fixed window of `press_window_seconds`."""

import json
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

FILE = Path(__file__).with_name("signin.json")


@dataclass(frozen=True)
class Policy:
    session_days: int
    idle_days: int
    touch_minutes: int
    pending_minutes: int
    max_pending: int
    unmapped_retention_days: int
    removed_keep_days: int
    erase_tick_s: int
    erase_warn_after_s: int
    press_window_seconds: int
    press_max: int

    def __post_init__(self) -> None:
        if min(self.session_days, self.idle_days, self.touch_minutes, self.pending_minutes, self.max_pending,
               self.unmapped_retention_days, self.removed_keep_days, self.erase_tick_s, self.erase_warn_after_s, self.press_window_seconds,
               self.press_max) < 1:
            raise ValueError("signin.json values must be at least 1")
        if self.idle_days > self.session_days:
            raise ValueError("idle_days cannot outlast session_days")
        if self.touch_minutes >= self.idle_days * 1440:
            raise ValueError("touch_minutes must be well inside idle_days")


def parse(raw: dict[str, Any]) -> Policy:
    """A Policy from the decoded JSON. Raises ValueError naming a key that is missing, unknown or not a whole number."""
    expected = {f.name for f in fields(Policy)}
    if set(raw) != expected:
        raise ValueError(f"signin.json keys: missing {sorted(expected - set(raw))}, unknown {sorted(set(raw) - expected)}")
    for key, value in raw.items():
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError(f"signin.json.{key} must be a whole number")
    return Policy(**raw)


def load(path: Path = FILE) -> Policy:
    return parse(json.loads(path.read_text(encoding="utf-8")))
