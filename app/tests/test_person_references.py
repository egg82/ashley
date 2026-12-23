"""`ashley.people.references` against the migrated schema: every foreign key to `people` has a declaration and every
declared key still exists, every bigint column named like a person's is declared or listed as not one, and every
reference with no key names a real column of the type it says."""

from collections.abc import Sequence

import psycopg
import pytest
from ashley.people.references import NOT_PEOPLE, REFERENCES, Held, Reference
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template

PERSON_NAMES = ("person_id", "owner_id", "speaker_id", "asker_id", "about_id")
TYPES: dict[Held, tuple[str, ...]] = {"bigint": ("int8",), "thread": ("text",), "json": ("jsonb", "text")}

KEYS = """
SELECT c.relname, a.attname FROM pg_constraint k
JOIN pg_class c ON c.oid = k.conrelid
CROSS JOIN LATERAL unnest(k.conkey, k.confkey) AS pair(own, target)
JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = pair.own
JOIN pg_attribute t ON t.attrelid = k.confrelid AND t.attnum = pair.target
WHERE k.contype = 'f' AND k.confrelid = 'people'::regclass AND t.attname = 'id'"""

COLUMNS = "SELECT table_name, column_name, udt_name FROM information_schema.columns WHERE table_schema = 'public'"


def keys_to_people(url: str) -> set[tuple[str, str]]:
    with psycopg.connect(url) as conn:
        return {(t, c) for t, c in conn.execute(KEYS).fetchall()}


def problems(url: str, references: Sequence[Reference] = REFERENCES) -> set[str]:
    keys = keys_to_people(url)
    with psycopg.connect(url) as conn:
        columns = {(t, c): kind for t, c, kind in conn.execute(COLUMNS).fetchall()}
    declared = {(r.table, r.column) for r in references}
    keyed = {(r.table, r.column) for r in references if r.held == "key"}
    named = {at for at, kind in columns.items()
             if kind == "int8" and (at[1].endswith("_by") or at[1] in PERSON_NAMES)}
    found = {f"undeclared key {t}.{c}" for t, c in keys - keyed}
    found |= {f"declared key is gone {t}.{c}" for t, c in keyed - keys}
    found |= {f"undeclared column {t}.{c}" for t, c in named - keys - declared - NOT_PEOPLE.keys()}
    found |= {f"listed as not a person but not such a column {t}.{c}"
              for t, c in NOT_PEOPLE.keys() - (named - keys - declared)}
    found |= {f"no such {r.held} column {r.table}.{r.column}" for r in references
              if r.held != "key" and ((r.table, r.column) in keys or columns.get((r.table, r.column)) not in TYPES[r.held])}
    return found


def change(url: str, statement: str) -> None:
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(statement.encode())


def test_every_reference_to_a_person_has_one_outcome(db_url: str) -> None:
    assert keys_to_people(db_url), "read no key to people, so nothing was checked"
    assert problems(db_url) == set()
    assert len({(r.table, r.column) for r in REFERENCES}) == len(REFERENCES)
    assert [r for r in REFERENCES if (r.rule is not None) != (r.outcome == "by_audience")] == []


@pytest.mark.parametrize(("statement", "expected"), [
    ("CREATE TABLE gifts (giver bigint REFERENCES people)", {"undeclared key gifts.giver"}),
    ("ALTER TABLE chats DROP CONSTRAINT chats_owner_id_household_id_fkey",
     {"declared key is gone chats.owner_id"}),
    ("CREATE TABLE gifts (wrapped_by bigint)", {"undeclared column gifts.wrapped_by"}),
    ("CREATE TABLE gifts (speaker_id bigint)", {"undeclared column gifts.speaker_id"}),
    ("ALTER TABLE outbox DROP COLUMN thread", {"no such thread column outbox.thread"}),
    ("ALTER TABLE facts DROP COLUMN superseded_by",
     {"listed as not a person but not such a column facts.superseded_by"}),
])
def test_a_schema_the_declarations_do_not_match_is_reported(db_url: str, statement: str, expected: set[str]) -> None:
    change(db_url, statement)
    assert problems(db_url) == expected


def test_a_keyless_declaration_of_a_column_with_a_key_is_reported(db_url: str) -> None:
    wrong = [r for r in REFERENCES if (r.table, r.column) != ("chats", "owner_id")]
    assert problems(db_url, [*wrong, Reference("chats", "owner_id", "bigint", "delete")]) == {
        "undeclared key chats.owner_id", "no such bigint column chats.owner_id"}
