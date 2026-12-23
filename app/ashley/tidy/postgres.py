"""Tidy in Postgres: tables `bench_tidy` (per bench, the versions the last finished pass saw, when a running pass took it
and when the link sweep last proposed for it) and `bench_findings`."""

from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from ..db.database import Database, DatabaseUnavailable
from ..db.removed import not_removed
from .tidy import KINDS, Finding, LinkCandidate, NewFinding, Tidy, TidyUnavailable


@contextmanager
def _translated() -> Generator[None]:
    try:
        yield
    except DatabaseUnavailable as e:
        raise TidyUnavailable("no database connection") from e
    except psycopg.OperationalError as e:
        raise TidyUnavailable("database unreachable") from e


_COLUMNS = "id, piece_id, kind, quote, by_piece_id, why, dismissed, link_kind"


def _finding(r: tuple[Any, ...]) -> Finding:
    return Finding(int(r[0]), int(r[1]), next(k for k in KINDS if k == r[2]), str(r[3]),
                   None if r[4] is None else int(r[4]), str(r[5]), bool(r[6]), r[7])


_CANDIDATES = f"""
    WITH live AS (
        SELECT b.id, b.household_id, b.owner_id, count(*) AS pieces,
               count(*) FILTER (WHERE NOT EXISTS (SELECT 1 FROM bench_links l WHERE l.bench_id = b.id
                                                  AND p.piece_id IN (l.from_piece, l.to_piece))) AS unlinked,
               greatest(b.opened_at,
                        (SELECT max(c.at) FROM bench_commands c WHERE c.bench_id = b.id AND c.outcome = 'accepted'
                         AND c.command->>'type' NOT IN ('cue', 'point', 'surfaced')),
                        (SELECT cv.last_activity_at FROM conversation_threads t
                         JOIN conversations cv ON cv.id = t.conversation_id AND cv.household_id = t.household_id
                         WHERE t.thread = 'bench:' || b.id AND t.household_id = b.household_id)) AS used_at
        FROM benches b JOIN bench_pieces p ON p.bench_id = b.id AND NOT p.shelved AND p.kind = ANY(%s)
        WHERE b.closed_at IS NULL AND {not_removed("b.owner_id")} GROUP BY b.id)
    SELECT live.household_id, live.owner_id, live.id FROM live LEFT JOIN bench_tidy t ON t.bench_id = live.id
    WHERE live.pieces >= %s AND live.unlinked >= %s * live.pieces AND live.used_at <= now() - make_interval(secs => %s)
      AND (t.links_at IS NULL OR t.links_at < live.used_at)
    ORDER BY live.used_at, live.id LIMIT %s"""


class PostgresTidy(Tidy):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def checked(self, bench_id: int) -> dict[int, int]:
        with _translated():
            async with self._database.connection() as conn:
                cur = await conn.execute("SELECT versions FROM bench_tidy WHERE bench_id = %s", (bench_id,))
                row = await cur.fetchone()
        return {} if row is None else {int(k): int(v) for k, v in row[0].items()}

    async def begin(self, household_id: int, bench_id: int, lock_s: int) -> bool:
        with _translated():
            async with self._database.connection() as conn:
                cur = await conn.execute(
                    "INSERT INTO bench_tidy (bench_id, household_id, running_at) VALUES (%s, %s, now()) "
                    "ON CONFLICT (bench_id) DO UPDATE SET running_at = now() WHERE bench_tidy.running_at IS NULL "
                    "OR bench_tidy.running_at < now() - make_interval(secs => %s) RETURNING bench_id",
                    (bench_id, household_id, lock_s))
                return await cur.fetchone() is not None

    async def finish(self, household_id: int, bench_id: int, versions: dict[int, int], found: tuple[NewFinding, ...],
                     keep_s: int) -> None:
        with _translated():
            async with self._database.connection() as conn:
                await conn.execute("DELETE FROM bench_findings WHERE bench_id = %s AND (NOT dismissed AND kind <> 'link' "
                                   "OR found_at < now() - make_interval(secs => %s))", (bench_id, keep_s))
                for f in found:
                    await conn.execute(
                        "INSERT INTO bench_findings (bench_id, household_id, piece_id, kind, quote, by_piece_id, why) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (bench_id, piece_id, quote) WHERE kind <> 'link' DO NOTHING",
                        (bench_id, household_id, f.piece_id, f.kind, f.quote, f.by_piece_id, f.why))
                await conn.execute(
                    "UPDATE bench_tidy SET versions = %s, checked_at = now(), running_at = NULL WHERE bench_id = %s",
                    (Jsonb({str(k): v for k, v in versions.items()}), bench_id))

    async def link_candidates(self, kinds: tuple[str, ...], min_pieces: int, unlinked_share: float, idle_s: int,
                              limit: int) -> tuple[LinkCandidate, ...]:
        with _translated():
            async with self._database.connection() as conn:
                cur = await conn.execute(_CANDIDATES, (list(kinds), min_pieces, unlinked_share, idle_s, limit))
                rows = await cur.fetchall()
        return tuple(LinkCandidate(int(r[0]), int(r[1]), int(r[2])) for r in rows)

    async def propose(self, household_id: int, bench_id: int, found: tuple[NewFinding, ...]) -> None:
        with _translated():
            async with self._database.connection() as conn:
                await conn.execute(
                    "INSERT INTO bench_tidy (bench_id, household_id, links_at) VALUES (%s, %s, now()) "
                    "ON CONFLICT (bench_id) DO UPDATE SET links_at = now()", (bench_id, household_id))
                for f in found:
                    await conn.execute(
                        "INSERT INTO bench_findings (bench_id, household_id, piece_id, kind, quote, by_piece_id, why, "
                        "link_kind) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
                        (bench_id, household_id, f.piece_id, f.kind, f.quote, f.by_piece_id, f.why, f.link_kind))

    async def release(self, bench_id: int) -> None:
        with _translated():
            async with self._database.connection() as conn:
                await conn.execute("UPDATE bench_tidy SET running_at = NULL WHERE bench_id = %s", (bench_id,))

    async def findings(self, bench_id: int) -> tuple[Finding, ...]:
        with _translated():
            async with self._database.connection() as conn:
                cur = await conn.execute(
                    f"SELECT {_COLUMNS} FROM bench_findings WHERE bench_id = %s ORDER BY id", (bench_id,))
                rows = await cur.fetchall()
        return tuple(_finding(r) for r in rows)

    async def take_links(self, bench_id: int) -> tuple[Finding, ...]:
        with _translated():
            async with self._database.connection() as conn:
                cur = await conn.execute(
                    f"UPDATE bench_findings SET dismissed = true WHERE bench_id = %s AND kind = 'link' AND NOT dismissed "
                    f"RETURNING {_COLUMNS}", (bench_id,))
                rows = await cur.fetchall()
        return tuple(sorted((_finding(r) for r in rows), key=lambda f: f.id))

    async def return_links(self, bench_id: int, finding_ids: tuple[int, ...]) -> None:
        with _translated():
            async with self._database.connection() as conn:
                await conn.execute("UPDATE bench_findings SET dismissed = false WHERE bench_id = %s AND kind = 'link' "
                                   "AND id = ANY(%s)", (bench_id, list(finding_ids)))

    async def dismiss(self, bench_id: int, finding_id: int) -> bool:
        with _translated():
            async with self._database.connection() as conn:
                cur = await conn.execute("UPDATE bench_findings SET dismissed = true WHERE bench_id = %s AND id = %s "
                                         "RETURNING id", (bench_id, finding_id))
                return await cur.fetchone() is not None

    async def clear(self, bench_id: int, finding_ids: tuple[int, ...]) -> None:
        if not finding_ids:
            return
        with _translated():
            async with self._database.connection() as conn:
                await conn.execute("DELETE FROM bench_findings WHERE bench_id = %s AND id = ANY(%s)",
                                   (bench_id, list(finding_ids)))
