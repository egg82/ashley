"""The pieces a turn touched and what it changed, read from the command log by `By.turn`: nothing is stored beside the
commands."""

from typing import Any

from psycopg import AsyncConnection

from .codec import decode_effect
from .commands import Linked, Unlinked, piece_of
from .model import Author, Owner
from .postgres_turn import NOT_UNDONE

Conn = AsyncConnection[tuple[Any, ...]]

# The piece ids an effect names, as `pieces_by_turn` reads them from its decoded form.
_EFFECT_IDS = ("(c.effect->>'piece_id', c.effect->'piece'->>'id', c.effect->>'from_id', "
               "c.effect->>'to_id')")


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


async def turns_of_pieces(conn: Conn, owner: Owner, pieces: frozenset[tuple[int, int]]
                          ) -> dict[tuple[int, int], tuple[tuple[int, bool], ...]]:
    """For each (bench id, piece id) of `pieces`, on a bench of `owner`, the turns of the accepted commands that touched
    the piece as `pieces_by_turn` counts it (either end of a link), in the log's order, so the turn that made it comes
    first; with each, whether the command was hers. A piece no turn touched has no entry. One statement, matching the
    effect's fields in the database so no effect is read."""
    if not pieces:
        return {}
    wanted = sorted(pieces)
    cur = await conn.execute(
        "SELECT w.bench_id, w.piece_id, (c.command->>'turn')::int, c.person_id IS NULL "
        "FROM unnest(%s::bigint[], %s::bigint[]) AS w(bench_id, piece_id) "
        "JOIN benches b ON b.id = w.bench_id AND b.household_id = %s AND b.owner_id = %s "
        "JOIN bench_commands c ON c.bench_id = w.bench_id AND c.outcome = 'accepted' AND c.command->>'turn' IS NOT NULL "
        f"AND w.piece_id::text IN {_EFFECT_IDS} ORDER BY c.seq",
        ([b for b, _ in wanted], [p for _, p in wanted], owner.household_id, owner.person_id))
    found: dict[tuple[int, int], list[tuple[int, bool]]] = {}
    for bench, piece, turn, hers in await cur.fetchall():
        found.setdefault((int(bench), int(piece)), []).append((int(turn), bool(hers)))
    return {k: tuple(v) for k, v in found.items()}


async def pieces_of_turns(conn: Conn, owner: Owner, turns: frozenset[tuple[int, int]]
                          ) -> dict[tuple[int, int], tuple[tuple[int, bool], ...]]:
    """For each (bench id, person turn id) of `turns`, on a bench of `owner`, the pieces the bench still holds (layout or
    shelf) that the turn's accepted commands touched, each with whether the command was hers. A turn with none has no
    entry. One statement."""
    if not turns:
        return {}
    wanted = sorted(turns)
    cur = await conn.execute(
        "SELECT DISTINCT w.bench_id, w.turn_id, p.piece_id, c.person_id IS NULL "
        "FROM unnest(%s::bigint[], %s::bigint[]) AS w(bench_id, turn_id) "
        "JOIN benches b ON b.id = w.bench_id AND b.household_id = %s AND b.owner_id = %s "
        "JOIN bench_commands c ON c.bench_id = w.bench_id AND c.outcome = 'accepted' "
        "AND (c.command->>'turn')::int = w.turn_id "
        f"JOIN bench_pieces p ON p.bench_id = c.bench_id AND p.piece_id::text IN {_EFFECT_IDS}",
        ([b for b, _ in wanted], [t for _, t in wanted], owner.household_id, owner.person_id))
    found: dict[tuple[int, int], list[tuple[int, bool]]] = {}
    for bench, turn, piece, hers in await cur.fetchall():
        found.setdefault((int(bench), int(turn)), []).append((int(piece), bool(hers)))
    return {k: tuple(v) for k, v in found.items()}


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
