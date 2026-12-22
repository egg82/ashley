"""Chats in Postgres, table `chats`; a conversation names its chat in `conversations.chat_id`."""

import logging
from typing import Any, LiteralString

import psycopg

from .. import logs
from ..db.database import Database, DatabaseUnavailable
from .chats import (Bench, Chat, ChatNotFound, Chats, ChatsUnavailable, Cursor, LastLine, Members, OnPage, Page,
                    TurnChat, UnknownBench, UnknownConversation, UnknownOwner)

log = logging.getLogger("ashley.chats")

_DOWN = (DatabaseUnavailable, psycopg.Error)

_ACTIVE = """greatest(h.created_at, (SELECT max(c.last_activity_at) FROM conversations c
                                     WHERE c.chat_id = h.id AND c.household_id = h.household_id))"""

_CHAT = f"h.id, h.household_id, h.owner_id, h.title, h.bench_id, h.created_at, {_ACTIVE}"

_MINE = "h.id = %(chat)s AND h.household_id = %(household)s AND h.owner_id = %(owner)s AND h.deleted_at IS NULL"

_LISTED = f"""
    SELECT * FROM (
        SELECT {_CHAT} AS active FROM chats h
        WHERE h.household_id = %(household)s AND h.owner_id = %(owner)s AND h.deleted_at IS NULL
          AND (NOT %(loose)s OR NOT EXISTS (
              SELECT 1 FROM benches b WHERE b.id = h.bench_id AND b.household_id = h.household_id AND b.listed))
          AND (%(bench)s::bigint IS NULL OR h.bench_id = %(bench)s)) listed
    WHERE %(at)s::timestamptz IS NULL OR (active, id) < (%(at)s::timestamptz, %(id)s::bigint)
    ORDER BY active DESC, id DESC
    LIMIT %(fetch)s
"""

_TAKES_PART = """EXISTS (SELECT 1 FROM conversation_participants cp
                         WHERE cp.conversation_id = c.id AND cp.person_id = %(owner)s)"""

_TURN_ON_BENCH = f"""
    SELECT 1 FROM turns t
    JOIN conversations c ON c.id = t.conversation_id AND c.household_id = t.household_id
    JOIN chats h ON h.id = c.chat_id AND h.household_id = c.household_id
    WHERE t.id = %(turn)s AND t.household_id = %(household)s AND t.author = 'person' AND t.speaker_id = %(owner)s
      AND h.owner_id = %(owner)s AND h.deleted_at IS NULL AND h.bench_id = %(bench)s AND {_TAKES_PART}"""

_OF_TURNS = f"""
    SELECT t.id, h.id, h.bench_id, EXISTS (SELECT 1 FROM turns a WHERE a.conversation_id = t.conversation_id
                                           AND a.answers = t.id AND NOT a.follows)
    FROM turns t
    JOIN conversations c ON c.id = t.conversation_id AND c.household_id = t.household_id
    JOIN chats h ON h.id = c.chat_id AND h.household_id = c.household_id
    WHERE t.id = ANY(%(turns)s) AND t.household_id = %(household)s AND t.author <> 'ashley' AND NOT c.eval
      AND h.owner_id = %(owner)s AND h.deleted_at IS NULL AND {_TAKES_PART}"""

_SPOKEN = f"""
    SELECT t.spoken FROM turns t
    JOIN conversations c ON c.id = t.conversation_id AND c.household_id = t.household_id
    JOIN chats h ON h.id = c.chat_id AND h.household_id = c.household_id
    WHERE t.id = %(turn)s AND t.household_id = %(household)s AND NOT c.eval AND {_MINE} AND {_TAKES_PART}
      AND (t.visibility <> 'private' OR t.owner_id IS NULL OR t.owner_id = %(owner)s)
      AND t.spoken IS NOT NULL AND t.at >= clock_timestamp() - make_interval(secs => %(within)s::double precision)"""

_LET_GO = """DELETE FROM conversation_threads t WHERE t.conversation_id = %(conversation)s
      AND t.household_id = %(household)s AND t.thread NOT LIKE 'chat:%%'
      AND EXISTS (SELECT 1 FROM chats h WHERE h.id = %(chat)s AND h.deleted_at IS NULL)"""

_OF_CHAT = f"""
    SELECT c.id, c.last_activity_at FROM conversations c
    WHERE c.household_id = %(household)s AND c.chat_id = %(chat)s AND NOT c.eval AND {_TAKES_PART}
      AND EXISTS (SELECT 1 FROM turns t WHERE t.conversation_id = c.id)
      AND (%(at)s::timestamptz IS NULL OR (c.last_activity_at, c.id) < (%(at)s::timestamptz, %(id)s::bigint))
    ORDER BY c.last_activity_at DESC, c.id DESC
    LIMIT %(fetch)s
"""


_ON_PAGE = f"""
    WITH heard AS (
        SELECT h.id AS chat, c.id AS conversation, c.last_activity_at, t.id, t.author, t.speaker_id, t.text, t.answers,
               t.follows
        FROM chats h
        JOIN conversations c ON c.chat_id = h.id AND c.household_id = h.household_id
        JOIN turns t ON t.conversation_id = c.id AND t.household_id = c.household_id
        WHERE h.id = ANY(%(chats)s) AND h.household_id = %(household)s AND h.owner_id = %(owner)s
          AND h.deleted_at IS NULL AND NOT c.eval AND {_TAKES_PART}
          AND (t.visibility <> 'private' OR t.owner_id IS NULL OR t.owner_id = %(owner)s)),
    kept AS (SELECT answers AS id FROM heard WHERE author = 'ashley' AND text = %(quiet)s AND answers IS NOT NULL),
    shown AS (
        SELECT * FROM heard WHERE NOT (author = 'ashley' AND text = %(quiet)s) AND id NOT IN (SELECT id FROM kept)),
    placed AS (
        SELECT shown.*, row_number() OVER (PARTITION BY chat ORDER BY last_activity_at DESC, conversation DESC,
                                           id DESC) AS place FROM shown)
    SELECT chat, id, author <> 'ashley',
           id IN (SELECT answers FROM shown WHERE answers IS NOT NULL AND NOT follows),
           CASE WHEN place = 1 THEN CASE WHEN author = 'ashley' THEN 'ashley'
                WHEN author = 'person' AND speaker_id = %(owner)s THEN 'person' ELSE 'other' END END,
           CASE WHEN place = 1 THEN left(text, %(chars)s) END
    FROM placed WHERE place = 1 OR author <> 'ashley'
"""


def _chat(row: tuple[Any, ...]) -> Chat:
    return Chat(int(row[0]), int(row[1]), int(row[2]), str(row[3]), None if row[4] is None else int(row[4]), row[5],
                row[6])


def _checked(title: str) -> str:
    if not title.strip() or "\x00" in title:
        raise ValueError("a chat's title is not only whitespace and holds no NUL")
    return title


class PostgresChats(Chats):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def create(self, household_id: int, owner_id: int, title: str, bench_id: int | None = None) -> Chat:
        query = (f"WITH h AS (INSERT INTO chats (household_id, owner_id, title, bench_id) SELECT %(household)s, "
                 f"%(owner)s, %(title)s, %(bench)s WHERE %(bench)s::bigint IS NULL OR EXISTS (SELECT 1 FROM benches "
                 f"WHERE id = %(bench)s AND household_id = %(household)s AND owner_id = %(owner)s) RETURNING *) "
                 f"SELECT {_CHAT} FROM h")
        params: dict[str, object] = {"household": household_id, "owner": owner_id, "title": _checked(title),
                                     "bench": bench_id}
        try:
            row = await self._one(query, params)
        except psycopg.errors.ForeignKeyViolation as e:
            raise UnknownOwner(f"person {owner_id} is not in household {household_id}") from e
        if row is None:
            raise UnknownBench(f"no bench {bench_id} of the chat's owner")
        made = _chat(row)
        logs.info(log, "chat.created", chat=made.id, owner=owner_id, bench=bench_id)
        return made

    async def form(self, household_id: int, owner_id: int, conversation_id: int, title: str,
                   let_go: bool = False) -> Chat:
        params = {"household": household_id, "owner": owner_id, "conversation": conversation_id, "title": _checked(title)}
        mine = f"c.id = %(conversation)s AND c.household_id = %(household)s AND {_TAKES_PART}"
        try:
            async with self._database.connection() as conn:
                held = await (await conn.execute(f"SELECT c.chat_id FROM conversations c WHERE {mine} FOR UPDATE OF c",
                                                 params)).fetchone()
                if held is None:
                    raise UnknownConversation(f"no conversation {conversation_id} of the chat's owner")
                now = held[0] is None
                chat_id = 0 if now else int(held[0])
                if now:
                    made = await (await conn.execute("INSERT INTO chats (household_id, owner_id, title) VALUES "
                                                     "(%(household)s, %(owner)s, %(title)s) RETURNING id", params)).fetchone()
                    assert made is not None
                    chat_id = int(made[0])
                    await conn.execute("UPDATE conversations SET chat_id = %s WHERE id = %s", (chat_id, conversation_id))
                row = await (await conn.execute(
                    f"SELECT {_CHAT} FROM chats h WHERE h.id = %s AND h.household_id = %s AND h.owner_id = %s",
                    (chat_id, household_id, owner_id))).fetchone()
                gone = 0
                if let_go and row is not None:
                    gone = (await conn.execute(_LET_GO, {**params, "chat": chat_id})).rowcount
        except psycopg.errors.ForeignKeyViolation as e:
            raise UnknownOwner(f"person {owner_id} is not in household {household_id}") from e
        except _DOWN as e:
            raise ChatsUnavailable("database unreachable") from e
        if row is None:
            raise ChatNotFound(f"no chat {chat_id}")
        logs.info(log, "chat.formed", chat=chat_id, conversation=conversation_id, now=now, threads_let_go=gone)
        return _chat(row)

    async def conversations(self, household_id: int, owner_id: int, chat_id: int, limit: int,
                            after: Cursor | None = None) -> Members:
        if limit < 1:
            raise ValueError("limit is at least 1")
        params = {"household": household_id, "owner": owner_id, "chat": chat_id, "fetch": limit + 1,
                  "at": None if after is None else after.last_active_at, "id": None if after is None else after.id}
        try:
            async with self._database.connection() as conn:
                if await (await conn.execute(f"SELECT 1 FROM chats h WHERE {_MINE}", params)).fetchone() is None:
                    raise ChatNotFound(f"no chat {chat_id}")
                rows = await (await conn.execute(_OF_CHAT, params)).fetchall()
        except _DOWN as e:
            raise ChatsUnavailable("database unreachable") from e
        more = rows[limit - 1] if len(rows) > limit else None
        logs.info(log, "chat.conversations", chat=chat_id, count=len(rows[:limit]), more=more is not None)
        return Members(tuple(int(r[0]) for r in rows[:limit]), None if more is None else Cursor(more[1], int(more[0])))

    async def get(self, household_id: int, owner_id: int, chat_id: int) -> Chat:
        row = await self._one(f"SELECT {_CHAT} FROM chats h WHERE {_MINE}",
                              {"chat": chat_id, "household": household_id, "owner": owner_id})
        if row is None:
            raise ChatNotFound(f"no chat {chat_id}")
        return _chat(row)

    async def of_owner(self, household_id: int, owner_id: int, limit: int, after: Cursor | None = None,
                       bench: Bench = None) -> Page:
        if limit < 1:
            raise ValueError("limit is at least 1")
        params = {"household": household_id, "owner": owner_id, "fetch": limit + 1, "loose": bench == "loose",
                  "bench": bench if isinstance(bench, int) else None,
                  "at": None if after is None else after.last_active_at, "id": None if after is None else after.id}
        try:
            async with self._database.connection() as conn:
                rows = await (await conn.execute(_LISTED, params)).fetchall()
        except _DOWN as e:
            raise ChatsUnavailable("database unreachable") from e
        items = tuple(_chat(r) for r in rows[:limit])
        more = items[-1] if len(rows) > limit else None
        logs.info(log, "chat.listed", owner=owner_id, count=len(items), more=more is not None)
        return Page(items, None if more is None else Cursor(more.last_active_at, more.id))

    async def rename(self, household_id: int, owner_id: int, chat_id: int, title: str) -> Chat:
        row = await self._one(
            f"WITH h AS (UPDATE chats h SET title = %(title)s WHERE {_MINE} RETURNING h.*) SELECT {_CHAT} FROM h",
            {"chat": chat_id, "household": household_id, "owner": owner_id, "title": _checked(title)})
        if row is None:
            raise ChatNotFound(f"no chat {chat_id}")
        logs.info(log, "chat.renamed", chat=chat_id)
        return _chat(row)

    async def delete(self, household_id: int, owner_id: int, chat_id: int) -> None:
        row = await self._one(f"UPDATE chats h SET deleted_at = now() WHERE {_MINE} RETURNING h.id",
                              {"chat": chat_id, "household": household_id, "owner": owner_id})
        if row is None:
            raise ChatNotFound(f"no chat {chat_id}")
        logs.info(log, "chat.deleted", chat=chat_id)

    async def attach(self, household_id: int, owner_id: int, chat_id: int, conversation_id: int) -> int:
        params = {"chat": chat_id, "household": household_id, "owner": owner_id, "conversation": conversation_id}
        mine = f"c.id = %(conversation)s AND c.household_id = %(household)s AND {_TAKES_PART}"
        try:
            async with self._database.connection() as conn:
                if await (await conn.execute(f"SELECT 1 FROM chats h WHERE {_MINE} FOR SHARE", params)).fetchone() is None:
                    raise ChatNotFound(f"no chat {chat_id}")
                cur = await conn.execute(
                    f"UPDATE conversations c SET chat_id = %(chat)s WHERE {mine} AND c.chat_id IS NULL RETURNING c.chat_id",
                    params)
                now = await cur.fetchone() is not None
                found = await (await conn.execute(f"SELECT c.chat_id FROM conversations c WHERE {mine}", params)).fetchone()
        except _DOWN as e:
            raise ChatsUnavailable("database unreachable") from e
        if found is None:
            raise UnknownConversation(f"no conversation {conversation_id} of the chat's owner")
        logs.info(log, "chat.attached", chat=chat_id, conversation=conversation_id, now=now)
        return int(found[0])

    async def set_bench(self, household_id: int, owner_id: int, chat_id: int, bench_id: int) -> int:
        params = {"chat": chat_id, "household": household_id, "owner": owner_id, "bench": bench_id}
        try:
            async with self._database.connection() as conn:
                if await (await conn.execute(f"SELECT 1 FROM chats h WHERE {_MINE} FOR UPDATE", params)).fetchone() is None:
                    raise ChatNotFound(f"no chat {chat_id}")
                owned = await (await conn.execute(
                    "SELECT 1 FROM benches WHERE id = %(bench)s AND household_id = %(household)s AND owner_id = %(owner)s",
                    params)).fetchone()
                if owned is None:
                    raise UnknownBench(f"no bench {bench_id} of the chat's owner")
                cur = await conn.execute(
                    f"UPDATE chats h SET bench_id = %(bench)s WHERE {_MINE} AND h.bench_id IS NULL RETURNING h.bench_id",
                    params)
                now = await cur.fetchone() is not None
                found = await (await conn.execute(f"SELECT h.bench_id FROM chats h WHERE {_MINE}", params)).fetchone()
        except _DOWN as e:
            raise ChatsUnavailable("database unreachable") from e
        assert found is not None
        logs.info(log, "chat.benched", chat=chat_id, bench=bench_id, now=now)
        return int(found[0])

    async def turn_on_bench(self, household_id: int, owner_id: int, turn_id: int, bench_id: int) -> bool:
        return await self._one(_TURN_ON_BENCH, {"turn": turn_id, "household": household_id, "owner": owner_id,
                                                "bench": bench_id}) is not None

    async def spoken(self, household_id: int, owner_id: int, chat_id: int, turn_id: int, within_s: int) -> str | None:
        row = await self._one(_SPOKEN, {"turn": turn_id, "chat": chat_id, "household": household_id,
                                        "owner": owner_id, "within": within_s})
        return None if row is None else row[0]

    async def of_turns(self, household_id: int, owner_id: int, turns: frozenset[int]) -> dict[int, TurnChat]:
        if not turns:
            return {}
        try:
            async with self._database.connection() as conn:
                rows = await (await conn.execute(
                    _OF_TURNS, {"turns": sorted(turns), "household": household_id, "owner": owner_id})).fetchall()
        except _DOWN as e:
            raise ChatsUnavailable("database unreachable") from e
        return {int(t): TurnChat(int(c), None if b is None else int(b), bool(a)) for t, c, b, a in rows}

    async def on_page(self, household_id: int, owner_id: int, chat_ids: frozenset[int], quiet: str,
                      chars: int) -> dict[int, OnPage]:
        if not chat_ids:
            return {}
        params = {"chats": sorted(chat_ids), "household": household_id, "owner": owner_id, "quiet": quiet,
                  "chars": chars}
        try:
            async with self._database.connection() as conn:
                rows = await (await conn.execute(_ON_PAGE, params)).fetchall()
        except _DOWN as e:
            raise ChatsUnavailable("database unreachable") from e
        last: dict[int, LastLine] = {}
        asked: dict[int, list[tuple[int, bool]]] = {}
        for chat, turn, theirs, answered, said_by, text in rows:
            if said_by is not None:
                last[int(chat)] = LastLine(said_by, str(text))
            if theirs:
                asked.setdefault(int(chat), []).append((int(turn), bool(answered)))
        return {chat: OnPage(line, tuple(asked.get(chat, ()))) for chat, line in last.items()}

    async def _one(self, query: LiteralString, params: dict[str, object]) -> tuple[Any, ...] | None:
        try:
            async with self._database.connection() as conn:
                return await (await conn.execute(query, params)).fetchone()
        except psycopg.errors.ForeignKeyViolation:
            raise
        except _DOWN as e:
            raise ChatsUnavailable("database unreachable") from e
