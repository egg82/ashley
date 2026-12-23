"""Which of a printer's faults say it is out of filament, and what its status says of it. `runout.json` holds the HMS short
codes ("MMMM_CCCC": `attr`'s high 16 bits and `code`'s low 16), the ones Bambuddy v1.3.1 classifies as `filamentRunout`
(`_HMS_FAILURE_REASONS`, `_hms_short_code`); a description's words are never read. Bambuddy names the slot that ran out
(`previous_tray`) only while the print is paused."""

import json
from pathlib import Path

from ..cameras.model import Runout
from . import wire
from .queueing import HT_FIRST

CODES: frozenset[str] = frozenset(json.loads(Path(__file__).with_name("runout.json").read_text())["runout"])
EXTERNAL = 254
_PAUSED = "PAUSE"


def short_code(fault: wire.Hms) -> str | None:
    """The fault's short code; None when it states no `attr` or its `code` is not hexadecimal."""
    if fault.attr is None:
        return None
    try:
        code = int(fault.code, 16)
    except ValueError:
        return None
    return f"{(fault.attr >> 16) & 0xFFFF:04X}_{code & 0xFFFF:04X}"


def faults(status: wire.Status) -> list[str]:
    """The runout codes among the printer's faults, each once."""
    return sorted({c for c in map(short_code, status.hms_errors) if c is not None and c in CODES})


def slot_of(status: wire.Status, tray: int | None) -> str | None:
    """The global tray id `tray` in the unit and slot numbers the printer tools use (both from 1), or the external spool;
    None for no tray or one no unit of the printer holds."""
    if tray is None:
        return None
    if tray == EXTERNAL:
        return "external spool"
    unit_id, slot = (tray, 0) if tray >= HT_FIRST else divmod(tray, 4)
    return next((f"AMS {n} slot {slot + 1}" for n, u in enumerate(status.ams, 1) if u.id == unit_id), None)


def read(status: wire.Status) -> Runout:
    paused = None if status.state is None else status.state == _PAUSED
    return Runout(slot_of(status, status.previous_tray) if paused else None, paused)
