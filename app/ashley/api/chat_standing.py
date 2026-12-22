"""Where a conversation stands with chats, for the reads that show it to the person (`api.chat`, `api.history`)."""

from .. import services
from ..chats.chats import ChatNotFound, Chats, ChatsUnavailable
from ..conversations.model import Conversation
from .models import ChatConversation


class OwnConversation(ChatConversation):
    """The read of a person's own thread: `chat_id` is their chat the conversation is in, and `continuable` whether it
    can be continued as one (`POST /api/chat/conversations/{id}/chat`)."""

    chat_id: int | None
    continuable: bool


async def standing(household_id: int, person_id: int, found: Conversation) -> tuple[int | None, bool]:
    """The person's chat the conversation is in, and whether it can be continued as one (`api.chat_continue`): the
    first None and the second True for a conversation in no chat; both None and False for an evaluation's, one in
    another person's or a deleted chat, and when chats cannot be read."""
    if found.eval:
        return None, False
    if found.chat_id is None:
        return None, True
    try:
        return (await services.get(Chats).get(household_id, person_id, found.chat_id)).id, False
    except (ChatNotFound, ChatsUnavailable):
        return None, False
