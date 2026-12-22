"""An exchange from a person's stream, or an earlier conversation, continued as a chat. The conversation becomes the
chat's and no other thread carries it on (`Chats.form`): what is said in the chat starts a conversation of
the chat, what is said to her stream afterwards starts one of its own, and both still read what was said here. Logs ids,
never titles or turns."""

from typing import Annotated

from fastapi import APIRouter, Path
from fastapi.responses import JSONResponse

from .. import services
from ..chats.chats import ChatNotFound, Chats, ChatsUnavailable, UnknownConversation
from ..conversations.conversations import Conversations, ConversationsUnavailable
from ..conversations.model import Conversation
from .chat_rows import summary
from .chats import PLACEHOLDER, WRITE, title_of, unavailable
from .chats_models import ChatSummary
from .history import heard_by
from .models import ErrorResponse
from .person import Person

router = APIRouter()


def _not_found() -> JSONResponse:
    return JSONResponse(status_code=404,
                        content=ErrorResponse(code="not_found", detail="no such conversation").model_dump())


def _title(found: Conversation, person_id: int) -> str:
    """The person's first words in it, as a chat's title."""
    said = next((t.text for t in found.turns
                 if t.author == "person" and t.speaker_id == person_id and heard_by(t, person_id)), None)
    return title_of(said) or PLACEHOLDER


@router.post("/api/chat/conversations/{conversation_id}/chat", response_model=ChatSummary, responses={
    **WRITE, 404: {"model": ErrorResponse, "description": "`not_found`: no conversation of yours has that id, or its "
                   "chat was deleted"},
    422: {"model": ErrorResponse, "description": "an id below 1 gets FastAPI's own validation error, which is not this "
          "schema"}})
async def continue_as_chat(signed_in: Person,
                           conversation_id: Annotated[int, Path(ge=1)]) -> ChatSummary | JSONResponse:
    """200 `ChatSummary`, the chat the conversation is in: a new loose one titled by the person's first words there when
    it was in none, so asking again answers the same chat. 401 `unauthorized`; 403 `forbidden`; 404 `not_found` for a
    conversation the person took no part in, a missing one, an evaluation's, one in another person's chat and one whose
    chat was deleted; 503 `unavailable`."""
    who = signed_in.person
    try:
        found = await services.get(Conversations).get(conversation_id)
        if (found is None or found.household_id != who.household_id or who.id not in found.participants
                or found.eval):
            return _not_found()
        chats = services.get(Chats)
        formed = await chats.form(who.household_id, who.id, conversation_id, _title(found, who.id), let_go=True)
        chat = await chats.get(who.household_id, who.id, formed.id)
    except (ChatNotFound, UnknownConversation):
        return _not_found()
    except (ChatsUnavailable, ConversationsUnavailable):
        return unavailable()
    return await summary(chat)
