"""The pieces a turn touched and what it changed, read from the command log by `By.turn`: nothing is stored beside the
commands."""

from typing import Any

from psycopg import AsyncConnection

from .codec import decode_effect
from .commands import Linked, Unlinked, piece_of
from .model import Author
from .postgres_turn import NOT_UNDONE

Conn = AsyncConnection[tuple[Any, ...]]


async def pieces_by_turn(conn: Conn, bench_id: int, turns: frozenset[int], author: Author = "ashley"
                         ) -> dict[int, tuple[int, ...]]:
    """For each of `turns` (person turn ids) that has accepted commands by `author` on the bench, the sorted ids of the
    pieces they touched: the piece each effect changed, both ends of a link. A command since undone still counts, since
    the line that made it still talks about that piece. A turn with no such commands has no entry. One statement, over
    the bench's commands that carry one of `turns`."""
    if not turns:
        return {}
    cur = await conn.execute(
        "SELECT (command->>'turn')::int, effect FROM bench_commands WHERE bench_id = %s AND outcome = 'accepted' "
        "AND (command->>'turn')::int = ANY(%s) AND (person_id IS NULL) = %s",
        (bench_id, sorted(turns), author == "ashley"))
    found: dict[int, set[int]] = {}
    for turn, raw in await cur.fetchall():
        effect = decode_effect(raw)
        ids = [effect.link.from_id, effect.link.to_id] if isinstance(effect, (Linked, Unlinked)) else [piece_of(effect)]
        found.setdefault(int(turn), set()).update(i for i in ids if i is not None)
    return {t: tuple(sorted(ids)) for t, ids in found.items() if ids}


async def changes_of_turn(conn: Conn, bench_id: int, turn: int) -> dict[str, int]:
    """How many accepted commands of hers of each type turn `turn` made on the bench that still stand: none no Undo names
    (`NOT_UNDONE`: an Undo, a Run, a Cue and the like), and none an accepted Undo took back. One statement."""
    cur = await conn.execute(
        "SELECT c.command->>'type', count(*) FROM bench_commands c WHERE c.bench_id = %s AND c.outcome = 'accepted' "
        "AND (c.command->>'turn')::int = %s AND c.person_id IS NULL AND NOT c.command->>'type' = ANY(%s) "
        "AND NOT EXISTS (SELECT 1 "
        "FROM bench_commands u WHERE u.bench_id = c.bench_id AND u.outcome = 'accepted' AND u.command->>'type' = 'undo' "
        "AND u.seq > c.seq AND (u.command->>'seq')::int = c.seq) GROUP BY 1", (bench_id, turn, list(NOT_UNDONE)))
    return {str(kind): int(n) for kind, n in await cur.fetchall()}
