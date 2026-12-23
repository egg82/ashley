"""The steps that erase what was a removed person's alone, as data built from `references.REFERENCES` (`decisions.md`,
"Erasing a person is a plan built from the list"). A reference whose row is deleted or emptied whoever could see it needs
nothing written here; any other is carried by a step in `NAMED`, and one no step carries stops the plan being built.
`NOT_BUILT` is what is still to be written."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import LiteralString

from psycopg import sql

from .postgres_removal_reads import OWN_WAKE
from .references import Reference

type Column = tuple[str, str]
"""A table and its column."""
type Statement = LiteralString | sql.Composed


@dataclass(frozen=True)
class Step:
    """One transaction of an erasure. `carries` are the references it settles. Each statement takes the parameter
    `person`, and finds nothing when it runs again."""

    name: str
    carries: tuple[Column, ...]
    statements: tuple[Statement, ...]


NAMED: tuple[Step, ...] = (
    Step("wakes", (("wakes", "person_id"),), (f"DELETE FROM wakes WHERE {OWN_WAKE}",)),
)
"""The steps written by hand, in the order they run, before every plain one."""

NOT_BUILT: frozenset[Column] = frozenset({
    ("facts", "owner_id"), ("facts", "about_id"),
    ("turns", "speaker_id"), ("turns", "owner_id"), ("turns", "shown"), ("turn_work", "checkpoint"),
    ("outbox", "thread"), ("conversation_threads", "thread"), ("conversation_participants", "person_id"),
    ("chats", "owner_id"),
    ("benches", "owner_id"), ("bench_commands", "person_id"), ("automation_shadows", "person_id"),
    ("connections", "person_id"),
    ("accounts", "person_id"),
})
"""The references no step erases yet, some of which a plain delete would get wrong: rows that others key to, or that a
later step still has to read. The plan raises while any is here; the step that carries one takes it off."""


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
