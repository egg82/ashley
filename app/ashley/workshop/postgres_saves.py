"""The workshop's save rows (`bench_saves`, `ashley.workshop.saves`), each function on a connection the caller holds,
in its transaction for a write."""

from collections.abc import Sequence
from typing import Any

from psycopg import AsyncConnection

from .commands import Effect, Saved, Unsaved
from .links import PieceLink
from .model import Owner
from .saves import SavedPiece, Saves, newest

Conn = AsyncConnection[tuple[Any, ...]]


async def held(conn: Conn, bench_id: int) -> Saves:
    """Every piece the bench holds saved, those off the layout included: what `decide` judges against."""
    cur = await conn.execute("SELECT piece_id FROM bench_saves WHERE bench_id = %s", (bench_id,))
    return frozenset(int(r[0]) for r in await cur.fetchall())


async def write(conn: Conn, bench_id: int, household_id: int, effect: Effect, seq: int) -> None:
    """Store what accepted command `seq` did to the bench's saves: a `Saved` adds its row, an `Unsaved` deletes it, any
    other effect writes nothing."""
    if isinstance(effect, Saved):
        await conn.execute("INSERT INTO bench_saves (bench_id, household_id, piece_id, seq) VALUES (%s, %s, %s, %s)",
                           (bench_id, household_id, effect.piece_id, seq))
    elif isinstance(effect, Unsaved):
        await conn.execute("DELETE FROM bench_saves WHERE bench_id = %s AND piece_id = %s", (bench_id, effect.piece_id))


_SAVED = ("SELECT s.id, s.bench_id, s.piece_id, s.saved_at FROM bench_saves s "
          "JOIN bench_pieces p ON p.bench_id = s.bench_id AND p.piece_id = s.piece_id ")


async def of_bench(conn: Conn, bench_id: int) -> tuple[SavedPiece, ...]:
    """The bench's saved pieces on its layout or shelf, the newest save first, each with its chain's newest version."""
    cur = await conn.execute(_SAVED + "WHERE s.bench_id = %s ORDER BY s.id DESC", (bench_id,))
    return await _resolved(conn, await cur.fetchall())


async def of_owner(conn: Conn, owner: Owner, bench_id: int | None, before: int | None,
                   limit: int) -> tuple[SavedPiece, ...]:
    """`owner`'s saved pieces across all their benches, open or closed, except an unlisted one no chat is on (a chat was
    filed from it, and its saves went with it); only bench `bench_id`'s when it is set. On a layout or shelf, the newest save first, at most `limit`, only those saved before save `before` when it is set."""
    cur = await conn.execute(
        _SAVED + "JOIN benches b ON b.id = s.bench_id AND b.household_id = s.household_id "
        "WHERE b.household_id = %s AND b.owner_id = %s AND (%s::bigint IS NULL OR s.bench_id = %s) "
        "AND (b.listed OR EXISTS (SELECT 1 FROM chats c WHERE c.bench_id = b.id AND c.household_id = b.household_id)) "
        "AND (%s::bigint IS NULL OR s.id < %s) ORDER BY s.id DESC LIMIT %s",
        (owner.household_id, owner.person_id, bench_id, bench_id, before, before, limit))
    return await _resolved(conn, await cur.fetchall())


async def _resolved(conn: Conn, found: Sequence[tuple[Any, ...]]) -> tuple[SavedPiece, ...]:
    """The rows (id, bench, piece, saved at) with each chain's newest version, walked over its bench's links and layout:
    two statements, whatever the number of benches."""
    benches = sorted({int(r[1]) for r in found})
    if not benches:
        return ()
    cur = await conn.execute("SELECT bench_id, from_piece, kind, to_piece FROM bench_links WHERE bench_id = ANY(%s)",
                             (benches,))
    links: dict[int, list[PieceLink]] = {}
    for b, f, k, t in await cur.fetchall():
        links.setdefault(int(b), []).append(PieceLink(int(f), str(k), int(t)))
    cur = await conn.execute("SELECT bench_id, piece_id FROM bench_pieces WHERE bench_id = ANY(%s) AND NOT shelved",
                             (benches,))
    on: dict[int, set[int]] = {}
    for b, p in await cur.fetchall():
        on.setdefault(int(b), set()).add(int(p))
    return tuple(SavedPiece(int(i), int(b), int(p), newest(int(p), links.get(int(b), ()), on.get(int(b), ())), at)
                 for i, b, p, at in found)
