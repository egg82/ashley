"""Full-text search over a person's own benches and their pieces, in SQL (`Workshop.search`)."""

from datetime import UTC
from typing import Any

from psycopg import AsyncConnection

from .model import Match, Owner

Connection = AsyncConnection[tuple[Any, ...]]

_SNIPPET = "'MaxFragments=1, MinWords=8, MaxWords=24, StartSel=\"\", StopSel=\"\"'"

_FOUND = f"""
    WITH q AS (SELECT plainto_tsquery('english', %(query)s) AS q),
    hits AS (
        SELECT b.id AS bench_id, b.title AS bench_title, NULL::integer AS piece_id, NULL::text AS kind,
               b.title AS title, b.title AS text, b.opened_at AS at, ts_rank(b.search, q.q) AS rank
        FROM benches b, q
        WHERE b.household_id = %(household)s AND b.owner_id = %(person)s AND b.listed AND b.search @@ q.q
        UNION ALL
        SELECT p.bench_id, b.title, p.piece_id, p.kind, p.title, p.title || E'\\n' || p.body, c.at,
               ts_rank(p.search, q.q)
        FROM bench_pieces p
        JOIN benches b ON b.id = p.bench_id AND b.household_id = p.household_id
        JOIN bench_commands c ON c.bench_id = p.bench_id AND c.seq = p.changed_by, q
        WHERE p.household_id = %(household)s AND b.owner_id = %(person)s AND b.listed AND p.kind = ANY(%(kinds)s)
          AND p.search @@ q.q),
    top AS (
        SELECT * FROM hits ORDER BY rank DESC, at DESC, bench_id DESC, piece_id NULLS FIRST LIMIT %(limit)s)
    SELECT bench_id, bench_title, piece_id, kind, title, at, ts_headline('english', text, q.q, {_SNIPPET}), rank
    FROM top, q
    ORDER BY rank DESC, at DESC, bench_id DESC, piece_id NULLS FIRST"""


async def found(conn: Connection, owner: Owner, query: str, kinds: list[str], limit: int) -> tuple[Match, ...]:
    cur = await conn.execute(_FOUND, {"household": owner.household_id, "person": owner.person_id, "query": query,
                                      "kinds": kinds, "limit": limit})
    return tuple(Match(r[0], r[1], r[2], r[3], r[4], r[5].astimezone(UTC), r[6], float(r[7]))
                 for r in await cur.fetchall())
