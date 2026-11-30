"""A Claude Code job's `machine` and `needs` in `bench_hand_off`, checked: the machine is a label of the person's, the
needs what its live report must show (`ashley.herdr.fit.Needs`). Bounds are the parser's, not the schema's."""

import re

from ..herdr.fit import Needs
from ..workshop.json_shape import list_of, object_of
from .bench_args import BadArguments

_KEYS = {"tools", "usb", "gpu", "memory_mb"}
TOOL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,63}")
USB = re.compile(r"[0-9a-f]{4}:[0-9a-f]{4}")
MAX_LISTED = 16
MAX_LABEL = 100


def machine(raw: object) -> str | None:
    if raw is None:
        return None
    if not isinstance(raw, str) or not 1 <= len(raw.strip()) <= MAX_LABEL:
        raise BadArguments(f"machine is the label of one of the person's machines, 1 to {MAX_LABEL} characters")
    return raw.strip()


def needs(raw: object) -> Needs:
    if raw is None:
        return Needs()
    got = object_of(raw)
    if got is None:
        raise BadArguments("needs is an object of tools, usb, gpu and memory_mb")
    unknown = sorted(set(got) - _KEYS)
    if unknown:
        raise BadArguments(f"{unknown[0]} is not a field of needs")
    gpu, memory = got.get("gpu", False), got.get("memory_mb")
    if type(gpu) is not bool:
        raise BadArguments("needs.gpu is true or false")
    if memory is not None and (type(memory) is not int or memory < 1):
        raise BadArguments("needs.memory_mb is a whole number of megabytes")
    return Needs(_names(got.get("tools", []), "tools", TOOL, "a program name such as pio"),
                 _names(got.get("usb", []), "usb", USB, "a USB id, four hex digits, a colon and four more"),
                 gpu, memory if isinstance(memory, int) else None)


def _names(raw: object, field: str, shape: re.Pattern[str], what: str) -> tuple[str, ...]:
    listed = list_of(raw)
    if listed is None or len(listed) > MAX_LISTED:
        raise BadArguments(f"needs.{field} is a list of at most {MAX_LISTED}")
    names: list[str] = []
    for item in listed:
        value = item.lower() if isinstance(item, str) and field == "usb" else item
        if not isinstance(value, str) or shape.fullmatch(value) is None:
            raise BadArguments(f"each of needs.{field} is {what}")
        names.append(value)
    return tuple(dict.fromkeys(names))
