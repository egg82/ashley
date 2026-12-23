"""The figures her reply says nothing measured (`Reply.unmeasured`) as her turn keeps them: none on a spoken turn, and
on a text turn the first `most` of at most `figure_chars` characters (`unmeasured.json`), blank and repeated ones left
out. Bounds live here, not in the reply schema, since a provider may refuse a schema bound. Each is kept as she wrote
it; a page lists them under her line."""

import json
from importlib import resources

from ..inference.reply import Reply
from .model import Inbound

_BOUNDS = json.loads(resources.files("ashley.channels").joinpath("unmeasured.json").read_text())
MOST: int = _BOUNDS["most"]
FIGURE_CHARS: int = _BOUNDS["figure_chars"]


def kept(reply: Reply, inbound: Inbound) -> tuple[str, ...]:
    if inbound.medium == "spoken":
        return ()
    figures = (f.strip() for f in reply.unmeasured)
    return tuple(dict.fromkeys(f for f in figures if f and len(f) <= FIGURE_CHARS))[:MOST]
