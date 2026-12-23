"""Proposals in Postgres: `proposals`, one row per proposal, deleted when taken, replaced or retired. A lapsed one is
kept until it has been raised again (`resurfaced_at`) and her answer to that turn is stored. Logs `proposal.retired`
with the proposal id and topic, never the payload."""

import logging
from datetime import UTC, datetime
from typing import Any, LiteralString

import psycopg
from psycopg.types.json import Jsonb

from .. import logs
from ..conversations.quiet import QUIET
from ..db.database import Database, DatabaseUnavailable
from . import asked
from .proposal_payloads import OUTSIDE, TOPICS, HeldCalls, Payload, Topic, check, encode, lapsed
from .proposals import Proposal, ProposalRefused, Proposals, ProposalsUnavailable, refusal

log = logging.getLogger("ashley.senses")

_COLUMNS: LiteralString = ("id, household_id, made_by, conversation_id, turn_id, coalesce(resurfaced_at, created_at), payload, "
                           "resurfaced_at IS NOT NULL, unasked, yes_label, no_label")
_ANSWERED: LiteralString = ("EXISTS (SELECT 1 FROM turns t WHERE t.answers = proposals.turn_id AND t.author = 'ashley' "
                            "AND NOT t.follows AND t.text <> %s)")
"""Her answer to the turn the row names is stored and said something."""
_NOTE_ASKED: LiteralString = (
    "UPDATE wakes SET asked = %s WHERE household_id = %s AND kind = 'reminder' AND ends_at IS NOT NULL AND id = (SELECT "
    "CASE WHEN t.source ~ '^wake:[0-9]{1,18}$' THEN substr(t.source, 6)::bigint END FROM turns t WHERE t.id = %s)")
"""Notes a held proposal on the errand's check whose turn made it; no row for any other turn."""
_TAKE: LiteralString = (
    "WITH taken AS (DELETE FROM proposals WHERE id = %s RETURNING id), noted AS (UPDATE wakes SET asked = asked || "
    "jsonb_build_object('answer', %s::text) FROM taken WHERE asked IS NOT NULL AND asked ->> 'proposal' = taken.id::text) "
    "SELECT id FROM taken")


class PostgresProposals(Proposals):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def propose[P: Payload](self, proposal: Proposal[P], ttl_s: float) -> int:
        check(proposal.payload)
        topic, stored = encode(proposal.payload)
        where = "*" if topic == OUTSIDE.name else proposal.conversation_id
        try:
            async with self._database.connection() as conn:
                await conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                                   (f"proposal:{proposal.made_by}:{where}:{topic}",))
                await conn.execute("DELETE FROM proposals WHERE made_by = %s AND topic = %s "
                                   "AND (%s OR conversation_id = %s)",
                                   (proposal.made_by, topic, topic == OUTSIDE.name, proposal.conversation_id))
                cur = await conn.execute(
                    "INSERT INTO proposals (household_id, made_by, conversation_id, turn_id, topic, payload, created_at, unasked, yes_label, no_label) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                    (proposal.household_id, proposal.made_by, proposal.conversation_id, proposal.turn_id, topic, Jsonb(stored),
                     proposal.proposed_at, proposal.unasked,
                     proposal.yes_label, proposal.no_label))
                made = await cur.fetchone()
                if made is not None and isinstance(proposal.payload, HeldCalls):
                    await conn.execute(_NOTE_ASKED, (Jsonb(asked.to_json(int(made[0]), [c.tool for c in proposal.payload.calls])),
                                                     proposal.household_id, proposal.turn_id))
                cur = await conn.execute("DELETE FROM proposals WHERE topic = %s AND resurfaced_at < now() - make_interval(secs => %s) "
                                         "AND " + _ANSWERED + " RETURNING id", (topic, ttl_s, QUIET))
                retired = await cur.fetchall()
        except (DatabaseUnavailable, psycopg.Error) as e:
            raise ProposalsUnavailable("database unavailable") from e
        if made is None:
            raise ProposalsUnavailable("the proposal was not stored")
        for row in retired:
            logs.info(log, "proposal.retired", proposal=row[0], topic=topic)
        return int(made[0])

    async def pending[P: Payload](self, made_by: int, conversation_id: int, topic: Topic[P]) -> Proposal[P] | None:
        found = await self._latest(made_by, conversation_id, topic)
        return None if found is None else found[1]

    async def take[P: Payload](self, made_by: int, conversation_id: int, topic: Topic[P], turn_id: int,
                               ttl_s: float, *, declined: bool = False) -> Proposal[P]:
        found = await self._latest(made_by, conversation_id, topic)
        if found is None:
            raise ProposalRefused("none")
        proposal_id, proposal = found
        why = refusal(proposal, turn_id, datetime.now(UTC), ttl_s)
        if why is not None:
            raise ProposalRefused(why)
        if await self._one(_TAKE, (proposal_id, "declined" if declined else "agreed")) is None:
            raise ProposalRefused("none")
        return proposal

    async def of(self, made_by: int) -> tuple[Proposal[Payload], ...]:
        topics = {t.name: t for t in TOPICS}
        try:
            async with self._database.connection() as conn:
                cur = await conn.execute("SELECT " + _COLUMNS + ", topic FROM proposals WHERE made_by = %s ORDER BY id DESC",
                                         (made_by,))
                rows = await cur.fetchall()
        except (DatabaseUnavailable, psycopg.Error) as e:
            raise ProposalsUnavailable("database unavailable") from e
        return tuple(_read(r, topics[r[11]]) for r in rows)

    async def resurface(self, proposal: Proposal[Payload], conversation_id: int, turn_id: int) -> bool:
        return await self._one(
            "UPDATE proposals SET resurfaced_at = now(), conversation_id = %s, turn_id = %s "
            "WHERE id = %s AND coalesce(resurfaced_at, created_at) = %s AND (resurfaced_at IS NULL OR NOT " + _ANSWERED
            + ") RETURNING id", (conversation_id, turn_id, proposal.id, proposal.proposed_at, QUIET)) is not None

    async def retire(self, proposal: Proposal[Payload]) -> bool:
        topic, _ = encode(proposal.payload)
        dropped = await self._one(
            "DELETE FROM proposals WHERE id = %s AND coalesce(resurfaced_at, created_at) = %s "
            "AND (%s OR (resurfaced_at IS NOT NULL AND " + _ANSWERED + ")) RETURNING id",
            (proposal.id, proposal.proposed_at, lapsed(proposal.payload, datetime.now(UTC)), QUIET))
        if dropped is not None:
            logs.info(log, "proposal.retired", proposal=proposal.id, topic=topic)
        return dropped is not None

    async def find[P: Payload](self, proposal_id: int, topic: Topic[P]) -> Proposal[P] | None:
        return await self._by_id(proposal_id, topic)

    async def take_by_id[P: Payload](self, proposal_id: int, topic: Topic[P], made_by: int, turn_id: int,
                                     ttl_s: float, *, declined: bool = False) -> Proposal[P]:
        proposal = await self._by_id(proposal_id, topic)
        if proposal is None:
            raise ProposalRefused("none")
        if proposal.made_by != made_by:
            raise ProposalRefused("not_yours")
        why = refusal(proposal, turn_id, datetime.now(UTC), ttl_s)
        if why is not None:
            raise ProposalRefused(why)
        if await self._one(_TAKE, (proposal_id, "declined" if declined else "agreed")) is None:
            raise ProposalRefused("none")
        return proposal

    async def _by_id[P: Payload](self, proposal_id: int, topic: Topic[P]) -> Proposal[P] | None:
        row = await self._one("SELECT " + _COLUMNS + " FROM proposals WHERE id = %s AND topic = %s", (proposal_id, topic.name))
        return None if row is None else _read(row, topic)

    async def _latest[P: Payload](self, made_by: int, conversation_id: int, topic: Topic[P]) -> tuple[int, Proposal[P]] | None:
        row = await self._one("SELECT " + _COLUMNS + " FROM proposals "
                              "WHERE made_by = %s AND (%s OR conversation_id = %s) AND topic = %s ORDER BY id DESC LIMIT 1",
                              (made_by, topic.scope == "person", conversation_id, topic.name))
        return None if row is None else (int(row[0]), _read(row, topic))

    async def _one(self, query: LiteralString, params: tuple[Any, ...]) -> tuple[Any, ...] | None:
        try:
            async with self._database.connection() as conn:
                cur = await conn.execute(query, params)
                return await cur.fetchone() if cur.description is not None else None
        except (DatabaseUnavailable, psycopg.Error) as e:
            raise ProposalsUnavailable("database unavailable") from e


def _read[P: Payload](row: tuple[Any, ...], topic: Topic[P]) -> Proposal[P]:
    return Proposal(int(row[1]), int(row[2]), int(row[3]), int(row[4]), row[5], topic.decode(row[6]), int(row[0]), bool(row[7]),
                    row[8], row[9], row[10])
