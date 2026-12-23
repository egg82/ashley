"""The steps that erase what was a removed person's alone, as data built from `references.REFERENCES` (`decisions.md`,
"Erasing a person is a plan built from the list"). A reference whose row is deleted or emptied whoever could see it needs
nothing written here; any other is carried by a step in `NAMED`, and one no step carries stops the plan being built.
`NOT_BUILT` is what is still to be written."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import LiteralString

from psycopg import sql

from .postgres_removal_reads import OWN_FACT, OWN_WAKE
from .postgres_theirs import MESSAGES, THREADS, WORK
from .references import Reference

type Column = tuple[str, str]
"""A table and its column."""
type Statement = LiteralString | sql.Composed


@dataclass(frozen=True)
class Step:
    """One part of an erasure. `carries` are the references it settles. Each statement takes the parameter `person`, and
    finds nothing when it runs again. Without `pick` the step is one transaction. With it, `pick` selects the ids of up to
    `batch` rows, the statements take them as `ids` in the same transaction, and that is repeated until it selects none.
    `left`, for a step that may have to leave rows for a later run, counts all of theirs still there."""

    name: str
    carries: tuple[Column, ...]
    statements: tuple[Statement, ...]
    pick: LiteralString | None = None
    left: LiteralString | None = None


BATCH = 500
"""How many rows a transaction of a step with a `pick` takes."""

_OWN_TURN: LiteralString = """visibility = 'private' AND (owner_id = %(person)s OR owner_id IS NULL
    AND EXISTS (SELECT 1 FROM conversation_participants p
                WHERE p.conversation_id = turns.conversation_id AND p.person_id = %(person)s)
    AND NOT EXISTS (SELECT 1 FROM conversation_participants p
                    WHERE p.conversation_id = turns.conversation_id AND p.person_id <> %(person)s))"""
"""A turn nobody else can read. One private to nobody is on the page of everyone who took part in its conversation
(`api.history.heard_by`), so it is theirs only when nobody else did."""

NAMED: tuple[Step, ...] = (
    Step("facts", (("facts", "about_id"),), (
        "UPDATE facts SET superseded_by = NULL WHERE superseded_by = ANY(%(ids)s)",
        "DELETE FROM facts WHERE id = ANY(%(ids)s)"),
        pick=f"SELECT id FROM facts WHERE {OWN_FACT} ORDER BY id LIMIT %(batch)s"),
    Step("fact_owners", (("facts", "owner_id"),), ("UPDATE facts SET owner_id = NULL WHERE id = ANY(%(ids)s)",),
         pick="SELECT id FROM facts WHERE owner_id = %(person)s AND visibility IN ('shared', 'members') "
              "ORDER BY id LIMIT %(batch)s"),
    Step("wakes", (("wakes", "person_id"),), (f"DELETE FROM wakes WHERE {OWN_WAKE}",)),
    Step("messages", (("outbox", "thread"),), (MESSAGES,)),
    Step("threads", (("conversation_threads", "thread"),), (THREADS,)),
    Step("work", (("turn_work", "checkpoint"),), (WORK,)),
    Step("turns", (("turns", "speaker_id"), ("turns", "owner_id"), ("turns", "shown")), (
        "UPDATE facts SET source_turn_id = NULL WHERE source_turn_id = ANY(%(ids)s)",
        "UPDATE turns a SET answers = NULL FROM turns t "
        "WHERE t.id = ANY(%(ids)s) AND a.conversation_id = t.conversation_id AND a.answers = t.id",
        "UPDATE turns SET carried_from = NULL WHERE carried_from = ANY(%(ids)s)",
        "UPDATE code_runs SET conversation_id = NULL, turn_id = NULL, call_id = NULL WHERE turn_id = ANY(%(ids)s) "
        "AND EXISTS (SELECT 1 FROM benches b WHERE b.id = bench_id AND b.owner_id IS DISTINCT FROM %(person)s)",
        "DELETE FROM turns WHERE id = ANY(%(ids)s)"),
        pick=f"SELECT id FROM turns WHERE {_OWN_TURN} ORDER BY id LIMIT %(batch)s"),
    Step("participants", (("conversation_participants", "person_id"),), (
        "DELETE FROM conversation_participants WHERE person_id = %(person)s AND conversation_id = ANY(%(ids)s)",),
        pick="SELECT conversation_id FROM conversation_participants WHERE person_id = %(person)s "
             "ORDER BY conversation_id LIMIT %(batch)s"),
    Step("chats", (("chats", "owner_id"),), (
        "UPDATE conversations SET chat_id = NULL WHERE chat_id = ANY(%(ids)s)",
        "DELETE FROM chats WHERE id = ANY(%(ids)s)"),
        pick="SELECT id FROM chats WHERE owner_id = %(person)s ORDER BY id LIMIT %(batch)s"),
    Step("benches", (("benches", "owner_id"), ("bench_commands", "person_id"), ("automation_shadows", "person_id")), (
        "UPDATE skill_versions SET bench_id = NULL WHERE bench_id = ANY(%(ids)s)",
        "DELETE FROM code_runs WHERE bench_id = ANY(%(ids)s)",
        "DELETE FROM automation_shadows WHERE bench_id = ANY(%(ids)s) AND ended_at IS NOT NULL",
        "DELETE FROM bench_installs WHERE bench_id = ANY(%(ids)s)",
        "DELETE FROM bench_links WHERE bench_id = ANY(%(ids)s)",
        "DELETE FROM bench_pieces WHERE bench_id = ANY(%(ids)s)",
        "DELETE FROM bench_reactions WHERE bench_id = ANY(%(ids)s)",
        "DELETE FROM bench_saves WHERE bench_id = ANY(%(ids)s)",
        "DELETE FROM bench_commands WHERE bench_id = ANY(%(ids)s)",
        "DELETE FROM benches WHERE id = ANY(%(ids)s)"),
        pick="SELECT id FROM benches WHERE owner_id = %(person)s AND NOT EXISTS (SELECT 1 FROM automation_shadows s "
             "WHERE s.bench_id = benches.id AND s.ended_at IS NULL) ORDER BY id LIMIT 1 FOR UPDATE",
        left="SELECT count(*) FROM benches WHERE owner_id = %(person)s"),
    Step("connections", (("connections", "person_id"),), (
        "DELETE FROM connection_settings_log WHERE connection_id IN "
        "(SELECT id FROM connections WHERE person_id = %(person)s)",
        "DELETE FROM connections WHERE person_id = %(person)s")),
)
"""The steps written by hand, in the order they run, before every plain one. `messages` and `threads` find a Discord DM by its
turns and a chat's thread by the chat; `turns` reads who took part. A run on a bench that is not theirs is shown there
whoever asked for it, so `turns` cuts it loose from the turn, whose deletion would take it.

`benches` takes one bench a transaction, locked so that nothing is written on it meanwhile. It leaves one with a shadow run
still going: the shadow job needs the bench to take the shadow out of the house. One that starts while the lock is waited
for is not seen by the `pick`; its row is not deleted, so its key refuses the bench's and the run fails, to be run again.
`connection_settings_log` has no key to
connections and holds the settings' values, so `connections` deletes it by hand."""

NOT_BUILT: frozenset[Column] = frozenset({
    ("accounts", "person_id"),
})
"""The references no step erases yet. The plan raises while any is here; the step that carries one takes it off."""


class Uncovered(Exception):
    """No step settles these references, so nothing may be erased."""

    def __init__(self, columns: Sequence[Column]) -> None:
        super().__init__("no step erases " + ", ".join(f"{table}.{column}" for table, column in columns))
        self.columns = tuple(columns)


def plan(references: Sequence[Reference]) -> tuple[Step, ...]:
    """Every step that settles `references`, in order. Raises Uncovered, naming each one that none does."""
    carried = {column: step for step in NAMED for column in step.carries}
    named: set[str] = set()
    plain: list[Step] = []
    uncovered: list[Column] = []
    for r in references:
        at = (r.table, r.column)
        if r.outcome == "keep":
            continue
        if at in NOT_BUILT:
            uncovered.append(at)
        elif at in carried:
            named.add(carried[at].name)
        elif r.held in ("key", "bigint") and r.outcome in ("delete", "clear"):
            plain.append(_plain(r))
        else:
            uncovered.append(at)
    if uncovered:
        raise Uncovered(uncovered)
    return (*(step for step in NAMED if step.name in named), *plain)


def _plain(r: Reference) -> Step:
    form = ("DELETE FROM {table} WHERE {column} = %(person)s" if r.outcome == "delete"
            else "UPDATE {table} SET {column} = NULL WHERE {column} = %(person)s")
    statement = sql.SQL(form).format(table=sql.Identifier(r.table), column=sql.Identifier(r.column))
    return Step(f"{r.table}.{r.column}", ((r.table, r.column),), (statement,))
