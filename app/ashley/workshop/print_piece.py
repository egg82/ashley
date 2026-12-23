"""A print piece's body (kind `print`, family `live`, format `print`): a reference to one entry of the household's print
queue, which the client shows as it stands now (`api.print_piece`). One JSON object of `print` (the entry's id, up to 12
digits) and `queued_at` (when the entry was made, ISO 8601 with its offset), both as `printing_queue` answered. The two
together name one print for good (`printing.model.PrintJob`). The body holds nothing of the print itself."""

import json
import re
from dataclasses import dataclass
from datetime import datetime

from .json_shape import object_of

_ID = re.compile(r"[0-9]{1,12}")


@dataclass(frozen=True)
class PrintRef:
    print: str
    queued_at: datetime


def reference_of(body: str) -> PrintRef | None:
    """The queue entry `body` names; None when it is empty or outside the shape above."""
    try:
        raw = object_of(json.loads(body))
    except ValueError:
        return None
    if raw is None or set(raw) != {"print", "queued_at"}:
        return None
    item, queued = raw["print"], raw["queued_at"]
    if not isinstance(item, str) or _ID.fullmatch(item) is None or not isinstance(queued, str):
        return None
    try:
        at = datetime.fromisoformat(queued)
    except ValueError:
        return None
    return None if at.tzinfo is None else PrintRef(item, at)


def well_formed(body: str) -> bool:
    """Whether `body` is empty (a draft) or a print reference of the shape above."""
    return not body.strip() or reference_of(body) is not None
