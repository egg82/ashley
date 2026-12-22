"""The Chats service (`ashley.services`): a person's chats, each a titled row the conversations that formed it name.
Callers import only this module; the Postgres implementation lives beside it.

A chat is its owner's alone: another person's chat, one in another household and a deleted one are the same
ChatNotFound as an id that never existed. When a chat was last active is read from its conversations each time, never
stored. Titles are stored and never logged."""

from abc import abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from ..services import Service


class ChatError(Exception):
    """Base of what the service raises on purpose."""


class ChatsUnavailable(ChatError):
    """The database could not be reached, or no Chats is wired. Nothing was written. Transient."""


class ChatNotFound(ChatError):
    """No chat of that owner has that id: missing, deleted, another person's or another household's."""


class UnknownOwner(ChatError):
    """The owner is not a person in that household."""


class UnknownConversation(ChatError):
    """No conversation of that household with that id has the chat's owner taking part."""


class UnknownBench(ChatError):
    """No bench of the chat's owner, in that household, has that id."""


@dataclass(frozen=True)
class Chat:
    """`last_active_at` is the latest `last_activity_at` of its conversations, or `created_at` when that is later or
    it has none. `bench_id` is None until the chat is given a bench: a project's, or its own unlisted one."""

    id: int
    household_id: int
    owner_id: int
    title: str
    bench_id: int | None
    created_at: datetime
    last_active_at: datetime


@dataclass(frozen=True)
class Cursor:
    """A place in the newest-first order of `Chats.of_owner`: the last activity and id of a page's last chat."""

    last_active_at: datetime
    id: int


@dataclass(frozen=True)
class Page:
    """Up to the asked number of chats, newest activity first. `next` is the cursor of the following page, None on the
    last."""

    items: tuple[Chat, ...]
    next: Cursor | None


@dataclass(frozen=True)
class TurnChat:
    """The chat a person turn is in, with the chat's bench; `answered` when a turn of hers answers it, which is what her
    pieces are drawn under."""

    chat_id: int
    bench_id: int | None
    answered: bool


@dataclass(frozen=True)
class Members:
    """Up to the asked number of conversation ids of one chat, newest activity first. `next` is the cursor of the
    following page, None on the last."""

    ids: tuple[int, ...]
    next: Cursor | None


@dataclass(frozen=True)
class LastLine:
    """A turn's text, cut to the length asked for. `said_by` is `ashley` for a turn of hers, `person` for one the chat's
    owner said, `other` for anyone else's (another participant's, or a line of the household's)."""

    said_by: Literal["person", "ashley", "other"]
    text: str


@dataclass(frozen=True)
class OnPage:
    """What the chat's page shows of its turns. `last` is the newest turn: the last one of the conversation most recently
    active. `asked` is every turn not hers, with whether a turn of hers answering it is shown."""

    last: LastLine
    asked: tuple[tuple[int, bool], ...]


Bench = int | Literal["loose"] | None
"""Which chats a list holds: None every one, `"loose"` those in no project (no bench, or one that is not listed), a
bench id those on that bench."""


class Chats(Service):
    @classmethod
    def null(cls) -> "Chats":
        return NullChats()

    @abstractmethod
    async def create(self, household_id: int, owner_id: int, title: str, bench_id: int | None = None) -> Chat:
        """A new chat of `owner_id`, titled `title`, with no conversation yet, now: loose, or on `bench_id`, one of the
        owner's benches, when it is set. Raises ValueError (before touching the database) for a blank title or one
        holding a NUL; UnknownOwner; UnknownBench. Logs `chat.created` with its id, the owner and the bench."""

    @abstractmethod
    async def form(self, household_id: int, owner_id: int, conversation_id: int, title: str,
                   let_go: bool = False) -> Chat:
        """The chat `conversation_id`, which the owner took part in, is in; when it is in none, a new loose chat titled
        `title` it is made one of, in one transaction, so two callers at once make one chat and never leave an empty
        one. A chat it is already in is returned as it stands, deleted or not. With `let_go`, in the same transaction and
        unless that chat is deleted, no thread but a chat's own (`chat:<id>`) carries the conversation any more, so the
        next turn on each starts another (`Conversations.for_thread`). Raises ValueError (before touching the
        database) as `create` does; UnknownConversation; ChatNotFound when the conversation's chat is another person's.
        Logs `chat.formed` with the chat, the conversation and whether the chat was made now."""

    @abstractmethod
    async def conversations(self, household_id: int, owner_id: int, chat_id: int, limit: int,
                            after: Cursor | None = None) -> Members:
        """The ids of the chat's conversations the owner took part in, that have a turn and are no evaluation's, newest
        activity first (ties by id, higher first); `next` is set when more follow, and passing it as `after` reads them.
        Raises ChatNotFound; ValueError (before touching the database) for a `limit` below 1. Reads only; logs
        `chat.conversations` with the chat, the count and whether more follow."""

    @abstractmethod
    async def get(self, household_id: int, owner_id: int, chat_id: int) -> Chat:
        """The chat as it stands. Raises ChatNotFound. Reads only."""

    @abstractmethod
    async def of_owner(self, household_id: int, owner_id: int, limit: int, after: Cursor | None = None,
                       bench: Bench = None) -> Page:
        """`owner_id`'s chats in `household_id`, newest activity first (ties by id, higher first); deleted ones are left
        out. At most `limit` come back; `next` is set when more follow, and passing it as `after` reads them. Raises
        ValueError (before touching the database) for a `limit` below 1. Reads only; logs `chat.listed` with the owner,
        the count and whether more follow."""

    @abstractmethod
    async def rename(self, household_id: int, owner_id: int, chat_id: int, title: str) -> Chat:
        """Retitle the chat; returns it as stored. Raises ValueError (before touching the database) as `create` does;
        ChatNotFound. Logs `chat.renamed` with its id."""

    @abstractmethod
    async def delete(self, household_id: int, owner_id: int, chat_id: int) -> None:
        """Delete the chat for its owner, now: from here on it is ChatNotFound and never listed. Its conversations and
        their turns are kept, and keep naming it. Raises ChatNotFound, so deleting twice raises the second time. Logs
        `chat.deleted` with its id."""

    @abstractmethod
    async def attach(self, household_id: int, owner_id: int, chat_id: int, conversation_id: int) -> int:
        """Make `conversation_id`, which the owner took part in, one of the chat's. A conversation's chat is set once:
        returns the chat it is in after the call, `chat_id` when attached now or before, another id when it was already
        another chat's (left as it was). Raises ChatNotFound; UnknownConversation. Logs `chat.attached` with both ids
        and whether it was attached now."""

    @abstractmethod
    async def set_bench(self, household_id: int, owner_id: int, chat_id: int, bench_id: int) -> int:
        """Make `bench_id`, one of the owner's benches, the chat's bench. A chat's bench is set once: returns the bench
        it has after the call, `bench_id` when set now or before, another id when it already had one (left as it was).
        Raises ChatNotFound; UnknownBench. Logs `chat.benched` with both ids and whether it was set now."""

    @abstractmethod
    async def turn_on_bench(self, household_id: int, owner_id: int, turn_id: int, bench_id: int) -> bool:
        """Whether `turn_id` is a turn `owner_id` said, in a conversation they took part in, of one of their chats (not
        deleted) whose bench is `bench_id`. Reads only."""

    @abstractmethod
    async def of_turns(self, household_id: int, owner_id: int, turns: frozenset[int]) -> dict[int, TurnChat]:
        """For each of `turns` that is a person's or the household's turn in a conversation `conversations` reads for one
        of `owner_id`'s chats (not deleted), that chat (`TurnChat`); any other turn has no entry. One statement. Reads
        only."""

    @abstractmethod
    async def spoken(self, household_id: int, owner_id: int, chat_id: int, turn_id: int, within_s: int) -> str | None:
        """What she said aloud with turn `turn_id` (`Turn.spoken`), when the chat is `owner_id`'s and not deleted, the
        turn is one it shows them (in a conversation `conversations` reads, not said privately to another person), has
        `spoken` and was stored at most `within_s` seconds ago by the database's clock; None otherwise. Reads only."""

    @abstractmethod
    async def on_page(self, household_id: int, owner_id: int, chat_ids: frozenset[int], quiet: str,
                      chars: int) -> dict[int, OnPage]:
        """For each of `chat_ids` that is a chat of `owner_id` (not deleted), what its page shows (`OnPage`) of the turns
        of the conversations `conversations` reads: not one said privately to another person, nor a turn of hers whose
        text is `quiet` or the turn it answers. The last line holds at most `chars` characters. A chat showing no turn
        has no entry. One statement however many chats. Reads only."""


class NullChats(Chats):
    """What a process without a database sees: every call raises ChatsUnavailable."""

    async def create(self, household_id: int, owner_id: int, title: str, bench_id: int | None = None) -> Chat:
        raise ChatsUnavailable("no chats are wired")

    async def form(self, household_id: int, owner_id: int, conversation_id: int, title: str,
                   let_go: bool = False) -> Chat:
        raise ChatsUnavailable("no chats are wired")

    async def conversations(self, household_id: int, owner_id: int, chat_id: int, limit: int,
                            after: Cursor | None = None) -> Members:
        raise ChatsUnavailable("no chats are wired")

    async def get(self, household_id: int, owner_id: int, chat_id: int) -> Chat:
        raise ChatsUnavailable("no chats are wired")

    async def of_owner(self, household_id: int, owner_id: int, limit: int, after: Cursor | None = None,
                       bench: Bench = None) -> Page:
        raise ChatsUnavailable("no chats are wired")

    async def rename(self, household_id: int, owner_id: int, chat_id: int, title: str) -> Chat:
        raise ChatsUnavailable("no chats are wired")

    async def delete(self, household_id: int, owner_id: int, chat_id: int) -> None:
        raise ChatsUnavailable("no chats are wired")

    async def attach(self, household_id: int, owner_id: int, chat_id: int, conversation_id: int) -> int:
        raise ChatsUnavailable("no chats are wired")

    async def set_bench(self, household_id: int, owner_id: int, chat_id: int, bench_id: int) -> int:
        raise ChatsUnavailable("no chats are wired")

    async def turn_on_bench(self, household_id: int, owner_id: int, turn_id: int, bench_id: int) -> bool:
        raise ChatsUnavailable("no chats are wired")

    async def of_turns(self, household_id: int, owner_id: int, turns: frozenset[int]) -> dict[int, TurnChat]:
        raise ChatsUnavailable("no chats are wired")

    async def spoken(self, household_id: int, owner_id: int, chat_id: int, turn_id: int, within_s: int) -> str | None:
        raise ChatsUnavailable("no chats are wired")

    async def on_page(self, household_id: int, owner_id: int, chat_ids: frozenset[int], quiet: str,
                      chars: int) -> dict[int, OnPage]:
        raise ChatsUnavailable("no chats are wired")
