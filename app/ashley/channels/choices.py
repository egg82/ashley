"""The answers her reply offers to its own question (`Reply.choices`) as her turn keeps them: none on a spoken turn,
which says them in its words instead, and on a text turn the first `most` labels of at most `label_chars` characters
(`choices.json`), blank and repeated ones left out. Bounds live here, not in the reply schema, since a provider may
refuse a schema bound. A page draws them as buttons under her latest line; a tap sends the label as the person's own
message."""

import json
from importlib import resources

from ..inference.reply import Reply
from .model import Inbound

_BOUNDS = json.loads(resources.files("ashley.channels").joinpath("choices.json").read_text())
MOST: int = _BOUNDS["most"]
LABEL_CHARS: int = _BOUNDS["label_chars"]


def kept(reply: Reply, inbound: Inbound) -> tuple[str, ...]:
    if inbound.medium == "spoken":
        return ()
    labels = (c.strip() for c in reply.choices)
    return tuple(dict.fromkeys(c for c in labels if c and len(c) <= LABEL_CHARS))[:MOST]
