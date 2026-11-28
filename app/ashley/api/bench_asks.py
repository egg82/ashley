"""The ask behind each of her turns in a bench's log, read from the conversation turn her changes name (`By.turn`): a
person's message by its first words, any other turn by the record that started it (`Turn.cause`). A turn the owner may
not hear is left out, by the rule the history route applies (`history.heard_by`). Logs ids and counts, never words."""

import logging
from collections.abc import Collection

from .. import logs, services
from ..conversations.conversations import Conversations, ConversationsUnavailable
from ..conversations.model import Turn
from ..people.people import People, PeopleUnavailable
from ..workshop.model import Owner
from .bench_ask_models import TurnAsk
from .history import heard_by
from .outside_models import ActionCause

log = logging.getLogger("ashley.api")

ASK_CHARS = 90
"""The most characters of a message the log shows."""


async def asks_of(owner: Owner, turn_ids: Collection[int]) -> list[TurnAsk]:
    """The ask of each of the turns `turn_ids` the bench's `owner` may hear; none while the conversations or the
    household cannot be read."""
    if not turn_ids:
        return []
    try:
        found = await services.get(Conversations).turns_by_id(owner.household_id, turn_ids)
        household = await services.get(People).household(owner.household_id)
    except (ConversationsUnavailable, PeopleUnavailable):
        logs.warning(log, "bench.asks_unavailable", turns=len(turn_ids))
        return []
    names = {} if household is None else {p.id: p.name for p in household.people}
    asked = [t for t in found if t.author != "ashley"]
    heard = [t for t in asked if heard_by(t, owner.person_id)]
    logs.info(log, "bench.asks", turns=len(asked), withheld=len(asked) - len(heard))
    return [_ask(t, names) for t in heard]


def _ask(turn: Turn, names: dict[int, str]) -> TurnAsk:
    if turn.author == "person":
        return TurnAsk(turn_id=turn.id, by="person", speaker=None if turn.speaker_id is None else names.get(turn.speaker_id),
                       excerpt=_excerpt(turn.text), cause=None)
    cause = None if turn.cause is None else ActionCause(kind=turn.cause.kind, id=turn.cause.id)
    return TurnAsk(turn_id=turn.id, by="household", speaker=None, excerpt=None, cause=cause)


def _excerpt(text: str) -> str:
    """The first `ASK_CHARS` characters of `text`, its whitespace collapsed, with an ellipsis when cut."""
    words = " ".join(text.split())
    return words if len(words) <= ASK_CHARS else words[:ASK_CHARS].rstrip() + "…"
