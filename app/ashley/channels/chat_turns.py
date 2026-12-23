"""A turn in a chat (`Inbound.chat_id`, thread `chat:<id>`) and a stream turn that forms one: the conversation a chat's
thread carries is made one of the chat's as the person's turn is stored, so continuing a chat after its conversation
closed starts a new conversation of the same chat; the bench of a chat turn is the chat's; and a turn on the person's
web stream that added a piece to a bench forms a chat of its conversation (`Chats.form`), titled as that bench is."""

import logging
from dataclasses import replace

from .. import logs, services
from ..chats.chats import ChatError, ChatNotFound, Chats, ChatsUnavailable
from ..conversations.conversations import Conversations, ConversationsUnavailable
from .model import Inbound

log = logging.getLogger("ashley.channels")


def thread_of(chat_id: int) -> str:
    return f"chat:{chat_id}"


def on_chat(household_id: int, speaker_id: int, chat_id: int, bench_id: int | None, text: str) -> Inbound:
    """A message in a chat as the turn loop takes it: on the chat's thread, its owner the speaker and the only audience,
    working the chat's bench `bench_id` when it has one."""
    return Inbound(household_id=household_id, thread=thread_of(chat_id), text=text, kind="chat", medium="text",
                   audience="owner", speaker_id=speaker_id, shared=False, place=None, channel="web", later=True,
                   later_by="turn", bench_id=bench_id, taint=None, chat_id=chat_id)


async def attached(inbound: Inbound, conversation_id: int) -> None:
    """Make the conversation `inbound`'s thread carries one of its chat's; nothing off a chat. A conversation another
    chat holds, or a chat deleted since the message came in, is left as it is, logged `chat.attach_skipped`. Raises
    ConversationsUnavailable when chats cannot be reached."""
    if inbound.chat_id is None or inbound.speaker_id is None:
        return
    try:
        got = await services.get(Chats).attach(inbound.household_id, inbound.speaker_id, inbound.chat_id, conversation_id)
    except ChatsUnavailable as e:
        raise ConversationsUnavailable("chats cannot be reached") from e
    except ChatError as e:
        logs.warning(log, "chat.attach_skipped", chat=inbound.chat_id, conversation=conversation_id,
                     error=type(e).__name__)
        return
    if got != inbound.chat_id:
        logs.warning(log, "chat.attach_skipped", chat=inbound.chat_id, conversation=conversation_id, held_by=got)


async def held_in(inbound: Inbound, conversation_id: int) -> Inbound:
    """The tap `inbound` (`Inbound.agree` or `decline`, made on the speaker's own web thread) on the thread where what it agrees to was
    held, in `conversation_id`: as it is while that thread still carries the conversation, else as a turn of the
    speaker's chat the conversation is in, else as it is. Reads only. Raises ConversationsUnavailable, also when chats
    cannot be reached."""
    conversations = services.get(Conversations)
    held = await conversations.get(conversation_id)
    if held is None or held.chat_id is None or inbound.speaker_id is None:
        return inbound
    own = await conversations.on_thread(inbound.household_id, inbound.thread)
    if own is not None and own.id == held.id and own.state != "closed":
        return inbound
    try:
        chat = await services.get(Chats).get(inbound.household_id, inbound.speaker_id, held.chat_id)
    except ChatNotFound:
        return inbound
    except ChatsUnavailable as e:
        raise ConversationsUnavailable("chats cannot be reached") from e
    on = on_chat(inbound.household_id, inbound.speaker_id, chat.id, chat.bench_id, inbound.text)
    return replace(on, agree=inbound.agree, decline=inbound.decline)


async def bench_of(inbound: Inbound) -> int | None:
    """The bench the turn is on: the one its page moved to, the thread's own, else its chat's (made during the turn, or
    by another pod's turn); None when it is on none or the chat cannot be read (logged `chat.bench_unavailable`)."""
    bench = inbound.bench_id if inbound.moved_to is None else inbound.moved_to
    if bench is not None or inbound.chat_id is None or inbound.speaker_id is None:
        return bench
    try:
        return (await services.get(Chats).get(inbound.household_id, inbound.speaker_id, inbound.chat_id)).bench_id
    except ChatError as e:
        logs.warning(log, "chat.bench_unavailable", chat=inbound.chat_id, error=type(e).__name__)
        return None


def forms(inbound: Inbound) -> bool:
    """Whether a piece her turn adds makes its conversation a chat: on the speaker's own web stream only."""
    return inbound.speaker_id is not None and inbound.thread == f"person:{inbound.speaker_id}:web"


async def formed(inbound: Inbound, conversation_id: int, title: str) -> None:
    """Form a chat of the stream conversation `conversation_id`, titled `title`, or leave it in the one it is in; nothing
    off the stream. A chat that cannot be formed is logged `chat.form_failed` and the turn goes on."""
    if not forms(inbound) or inbound.speaker_id is None:
        return
    try:
        await services.get(Chats).form(inbound.household_id, inbound.speaker_id, conversation_id, title)
    except (ChatError, ValueError) as e:
        logs.warning(log, "chat.form_failed", conversation=conversation_id, error=type(e).__name__)
