"""Rows for the erasure's tests, each marked at insertion with what erasing a person does to it, and every table read whole."""

import json
from dataclasses import dataclass, field
from typing import Any

import psycopg
from psycopg import sql

type Row = dict[str, Any]
type Tables = dict[str, list[str]]
"""Every table's rows as JSON text, sorted."""

TABLES = "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
STORED = ("SELECT column_name FROM information_schema.columns WHERE table_schema = 'public' AND table_name = %s "
          "AND is_generated = 'NEVER' ORDER BY ordinal_position")


def text(row: Row) -> str:
    return json.dumps(row, sort_keys=True)


def dump(url: str) -> Tables:
    with psycopg.connect(url) as conn:
        tables: Tables = {str(r[0]): [] for r in conn.execute(TABLES).fetchall()}
        each = (sql.SQL("SELECT {}, to_jsonb(t) FROM {} t").format(sql.Literal(n), sql.Identifier(n)) for n in tables)
        for name, row in conn.execute(sql.SQL(" UNION ALL ").join(each)).fetchall():
            tables[name].append(text(row))
    return {name: sorted(rows) for name, rows in tables.items()}


@dataclass
class Marks:
    """What erasing one person does: `gone`, the rows it takes, as (table, row), parents first; `emptied`, those that stay
    with some columns made null, as (table, row, columns); `ends`, the person's own row in `people`, which the end of the
    erasure changes (`ERASED_ROW`)."""

    gone: list[tuple[str, Row]] = field(default_factory=list[tuple[str, Row]])
    emptied: list[tuple[str, Row, tuple[str, ...]]] = field(default_factory=list[tuple[str, Row, tuple[str, ...]]])
    ends: list[Row] = field(default_factory=list[Row])

    def __add__(self, other: "Marks") -> "Marks":
        return Marks(self.gone + other.gone, self.emptied + other.emptied, self.ends + other.ends)


@dataclass
class Seeds:
    conn: psycopg.Connection[tuple[Any, ...]]
    marks: dict[int, Marks] = field(default_factory=dict[int, Marks])

    def put(self, table: str, erased_with: int | None = None, **values: object) -> Row:
        made = self.conn.execute(sql.SQL("INSERT INTO {t} ({c}) VALUES ({v}) RETURNING to_jsonb({t}.*)").format(
            t=sql.Identifier(table), c=sql.SQL(", ").join(map(sql.Identifier, values)),
            v=sql.SQL(", ").join([sql.Placeholder()] * len(values))), tuple(values.values())).fetchone()
        assert made is not None
        row: Row = made[0]
        if erased_with is not None:
            self.marks.setdefault(erased_with, Marks()).gone.append((table, row))
        return row

    def put_emptied(self, table: str, erased_with: int, columns: tuple[str, ...], **values: object) -> Row:
        """A row that stays when the person is erased, with `columns` made null."""
        row = self.put(table, None, **values)
        assert all(row[c] is not None for c in columns)
        self.marks.setdefault(erased_with, Marks()).emptied.append((table, row, columns))
        return row


ERASED_ROW: Row = {"admin": False, "quiet_from": None, "quiet_to": None, "quiet_timezone": None}
"""What the end of an erasure leaves of the person's own row, but for the two marks of the erasure itself."""
_PUT_BACK = ("UPDATE people SET (erasing_at, erased_at, admin, quiet_from, quiet_to, quiet_timezone) = (SELECT NULL::timestamptz, "
             "NULL::timestamptz, r.admin, r.quiet_from, r.quiet_to, r.quiet_timezone FROM jsonb_populate_record(NULL::people, %s) r) "
             "WHERE id = %s")


def after(before: Tables, marks: Marks) -> Tables:
    """Every table as erasing the person must leave it. Each marked row must have been there."""
    left = {table: list(rows) for table, rows in before.items()}
    for table, row in marks.gone:
        left[table].remove(text(row))
    for table, row, columns in marks.emptied:
        left[table].remove(text(row))
        left[table].append(text({**row, **dict.fromkeys(columns)}))
    for row in marks.ends:
        left["people"].remove(text(row))
        left["people"].append(text({**row, **ERASED_ROW}))
    return {table: sorted(rows) for table, rows in left.items()}


def put_back(url: str, marks: Marks) -> None:
    """Undo an erasure, so the next can start from the same rows."""
    with psycopg.connect(url) as conn:
        for row in marks.ends:
            conn.execute(_PUT_BACK, (text(row), row["id"]))
        for table, row in marks.gone:
            stored = sql.SQL(", ").join(sql.Identifier(r[0]) for r in conn.execute(STORED, (table,)).fetchall())
            conn.execute(sql.SQL("INSERT INTO {t} ({c}) OVERRIDING SYSTEM VALUE SELECT {c} FROM "
                                 "jsonb_populate_record(NULL::{t}, %s) ON CONFLICT DO NOTHING").format(
                                     t=sql.Identifier(table), c=stored), (text(row),))
        for table, row, columns in marks.emptied:
            conn.execute(sql.SQL("UPDATE {} t SET {} WHERE to_jsonb(t) = %s::jsonb").format(
                sql.Identifier(table), sql.SQL(", ").join(sql.SQL("{} = %s").format(sql.Identifier(c)) for c in columns)),
                (*(row[c] for c in columns), text({**row, **dict.fromkeys(columns)})))
