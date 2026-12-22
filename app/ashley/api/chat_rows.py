"""A chat as the lists show it: its row, with the newest line its page shows and how many results it draws. A page of
chats costs one read of the turns and one of the benches' commands, however many chats it holds."""

import logging
from collections.abc import Sequence

from .. import logs, services
from ..chats.chats import Chat, Chats, ChatsUnavailable, OnPage
from ..conversations.quiet import QUIET
from ..workshop.model import Owner
from ..workshop.workshop import Workshop, WorkshopError
from .chats_models import ChatLastLine, ChatSummary

log = logging.getLogger("ashley.api")

LINE_CHARS = 200


async def summary(chat: Chat) -> ChatSummary:
    return (await summaries(chat.household_id, chat.owner_id, (chat,)))[0]


async def summaries(household_id: int, person_id: int, chats: Sequence[Chat]) -> list[ChatSummary]:
    """`chats`, all the person's own, in their order. A read that fails leaves what it would have filled null, logged
    `chat.lines_unavailable` or `chat.results_unavailable`, so a write already made still answers."""
    try:
        pages = await services.get(Chats).on_page(household_id, person_id, frozenset(c.id for c in chats), QUIET,
                                                  LINE_CHARS)
    except ChatsUnavailable:
        logs.warning(log, "chat.lines_unavailable", person=person_id, count=len(chats))
        return [_row(c, None, None) for c in chats]
    results = await _results(Owner(household_id, person_id), chats, pages)
    return [_row(c, pages.get(c.id), None if results is None else results[c.id]) for c in chats]


async def _results(owner: Owner, chats: Sequence[Chat], pages: dict[int, OnPage]) -> dict[int, int] | None:
    """How many distinct pieces each chat's page draws, as `chat_pieces.under_answers` places them: hers under her answer
    to a turn, a person's own under their turn. None when the benches could not be read."""
    asked = {c.id: (c.bench_id, pages[c.id].asked) for c in chats if c.bench_id is not None and c.id in pages}
    wanted = frozenset((bench, turn) for bench, turns in asked.values() for turn, _ in turns)
    try:
        touched = await services.get(Workshop).pieces_of_turns(owner, wanted) if wanted else {}
    except WorkshopError:
        logs.warning(log, "chat.results_unavailable", person=owner.person_id, count=len(chats))
        return None
    found = {c.id: 0 for c in chats}
    for chat, (bench, turns) in asked.items():
        found[chat] = len({piece for turn, answered in turns for piece, hers in touched.get((bench, turn), ())
                           if answered or not hers})
    return found


def _row(chat: Chat, page: OnPage | None, results: int | None) -> ChatSummary:
    line = None if page is None else ChatLastLine(said_by=page.last.said_by, text=page.last.text)
    return ChatSummary(id=chat.id, title=chat.title, bench_id=chat.bench_id, created_at=chat.created_at,
                       last_active_at=chat.last_active_at, last_line=line, results=results)
