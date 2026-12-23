"""Google Calendar's tunables, data in `google.json` beside this module: how long one call may take (`timeout_s`) and
the most bytes read of its answer (`page_bytes`); the calendars asked for in one page of the listing (`list_page_size`)
and the most pages of it (`list_pages`); the events asked for in one page (`event_page_size`) and the most pages read of
one calendar, soonest first (`event_pages`); the most calendars of one connection asked at once (`parallel`); and the
longest title, place or calendar name kept (`text_chars`)."""

import json
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

FILE = Path(__file__).with_name("google.json")


@dataclass(frozen=True)
class GoogleCalendarConfig:
    timeout_s: int
    page_bytes: int
    list_page_size: int
    list_pages: int
    event_page_size: int
    event_pages: int
    parallel: int
    text_chars: int


def load() -> GoogleCalendarConfig:
    """The tunables shipped in `google.json`. Raises ValueError as `parse`."""
    return parse(json.loads(FILE.read_text()))


def parse(data: object) -> GoogleCalendarConfig:
    """A GoogleCalendarConfig from parsed JSON. Raises ValueError for a missing or unknown key or a value that is not a
    positive integer."""
    loose: Any = data
    if not isinstance(data, dict):
        raise ValueError("google calendar config is an object")
    raw = dict[object, object](loose)
    names = [f.name for f in fields(GoogleCalendarConfig)]
    missing = [n for n in names if n not in raw]
    unknown = sorted(str(k) for k in raw if k not in names)
    if missing or unknown:
        raise ValueError(f"google calendar config keys: missing {missing}, unknown {unknown}")
    return GoogleCalendarConfig(**{n: _count(n, raw[n]) for n in names})


def _count(name: str, value: object) -> int:
    if type(value) is not int or value <= 0:
        raise ValueError(f"{name}: expected a positive integer")
    return value
