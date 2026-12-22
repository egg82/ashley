"""The turn a person's own change to a bench belongs to (`By.turn`): one of their turns in a conversation of their chat
on that bench, named by the page that sent the change from the chat, so the piece it makes is drawn under that turn."""

from typing import Annotated

from fastapi import Query

from .. import services
from ..chats.chats import Chats
from ..workshop.model import By, Owner

TurnId = Annotated[int | None, Query(ge=1, description="The person's own turn, in a conversation of their chat on this "
                                     "bench, that the change belongs to; it is drawn under that turn")]
NOT_YOURS = "that turn is not one of yours on this bench's chat"


async def by_of(owner: Owner, bench_id: int, turn_id: int | None) -> By | None:
    """The person as the author of a change, carrying `turn_id` when it is set; None when it is not one of their turns
    on the bench's chat (`Chats.turn_on_bench`). Raises ChatsUnavailable."""
    if turn_id is None:
        return By(owner.person_id)
    mine = await services.get(Chats).turn_on_bench(owner.household_id, owner.person_id, turn_id, bench_id)
    return By(owner.person_id, turn=turn_id) if mine else None
