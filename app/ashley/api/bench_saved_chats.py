"""Saves as the wire carries them, each with its chat: the workshop says which turns touched a piece and the chats which
chat each turn is in, joined here since neither package imports the other."""

from collections.abc import Sequence

from .. import services
from ..chats.chats import Chats
from ..workshop.model import Owner
from ..workshop.saves import SavedPiece as Save
from ..workshop.workshop import Workshop
from .bench_saved_models import SavedPiece, saved_piece


async def with_chats(owner: Owner, saves: Sequence[Save]) -> list[SavedPiece]:
    """`saves` of `owner`'s with each one's `SavedPiece.chat_id`: her pieces are drawn under the answer to a turn, the
    person's own under the turn itself. Two reads, whatever the number of saves, none for no saves. Raises
    WorkshopUnavailable and ChatsUnavailable."""
    if not saves:
        return []
    turns = await services.get(Workshop).piece_turns(owner, frozenset((s.bench_id, s.newest_id) for s in saves))
    at = await services.get(Chats).of_turns(owner.household_id, owner.person_id,
                                            frozenset(t for found in turns.values() for t, _ in found))
    chats: dict[int, int] = {}
    for save in saves:
        for turn, hers in turns.get((save.bench_id, save.newest_id), ()):
            chat = at.get(turn)
            if chat is not None and chat.bench_id == save.bench_id and (chat.answered or not hers):
                chats[save.id] = chat.chat_id
                break
    return [saved_piece(s, chats.get(s.id)) for s in saves]
