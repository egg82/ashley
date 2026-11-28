"""What is waiting for the speaker's OK, for her prompt (`persona.Context.waiting`), so she can name it when they say yes
or no, or ask what is waiting. Read only on a turn that is offered `carry_out` (`tools.outside`): that is the turn that may
answer it. One line per held proposal of theirs the board lists (`board.pending`), its summaries as code wrote them.
A board that cannot be read is logged `waiting.unavailable` and the turn goes on without the lines."""

import logging

from .. import logs
from ..tools.outside import CARRY_OUT
from ..tools.tools import Catalogue
from . import board
from .model import Inbound
from .speaker import Who

log = logging.getLogger("ashley.channels")


async def lines(inbound: Inbound, who: Who, catalogue: Catalogue | None) -> tuple[str, ...]:
    """The summaries of each held proposal the speaker can agree to now, newest first; nothing when the turn is not
    offered `carry_out`, the speaker is unknown or the board cannot be read."""
    if catalogue is None or who.speaker is None or not any(s.name == CARRY_OUT for s in catalogue.specs):
        return ()
    try:
        found = await board.pending(inbound.household_id, who.speaker.id)
    except board.BoardUnavailable:
        logs.warning(log, "waiting.unavailable", person=who.speaker.id)
        return ()
    return tuple(p.summary for p in found if p.tap)
