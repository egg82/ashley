"""What a change in the house came to, in a line the household may read: written from the house's own names and the states
the call's result reports, never from an argument of the call."""

from collections.abc import Sequence

from ..home_assistant.house import State

THINGS = 3
"""The most things one clause names; the rest are counted."""
NAME_CHARS = 40
_STATES = {state: state.replace("_", " ") for state in (
    "on", "off", "open", "closed", "opening", "closing", "locked", "unlocked", "locking", "unlocking", "jammed",
    "playing", "paused", "idle", "standby", "cleaning", "docked", "returning", "disarmed", "arming", "armed_away",
    "armed_home", "armed_night", "unavailable")}
"""The states said as they are. Any other (a number, a time, a mode, a text field's words, which may be an argument) is
not repeated: the thing is only said to have changed."""


def of(changed: Sequence[State], unchanged: Sequence[str]) -> str:
    """The line for a call that changed `changed` and reported no change for the things named `unchanged`."""
    moved = _listed([f"{_short(s.name)} {_STATES.get(s.state, 'changed')}" for s in changed])
    if not unchanged:
        return moved or "No change reported in the house"
    still = f"no change reported for {_listed([_short(n) for n in unchanged])}"
    return f"{moved}; {still}" if moved else f"N{still[1:]}"


def _short(name: str) -> str:
    name = " ".join(name.split())
    return name if len(name) <= NAME_CHARS else f"{name[:NAME_CHARS - 1]}…"


def _listed(items: Sequence[str]) -> str:
    more = len(items) - THINGS
    if more > 0:
        return f"{', '.join(items[:THINGS])} and {more} more"
    return " and ".join([", ".join(items[:-1]), items[-1]] if len(items) > 1 else items)
