"""The migration that adds a person's removal, found by its name so a renumber changes nothing: everyone already there
comes across not removed, and downgrading drops the columns."""

import psycopg
from alembic import command
from ashley.db.migrate import alembic_config
from contract.conversations_support import household, person
from test_proposals_migration import revision_named

ADDED = {"removed_at", "removed_by", "erased_at"}


def columns(url: str) -> set[str]:
    with psycopg.connect(url) as conn:
        rows = conn.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'people'").fetchall()
    return {r[0] for r in rows}


def test_everyone_comes_across_not_removed(empty_database: str) -> None:
    this, before = revision_named("people_removed")
    command.upgrade(alembic_config(empty_database), before)
    assert not columns(empty_database) & ADDED
    person(empty_database, household(empty_database), "Kestrel")
    command.upgrade(alembic_config(empty_database), this)
    with psycopg.connect(empty_database) as conn:
        assert conn.execute("SELECT name, removed_at, removed_by, erased_at FROM people").fetchall() == [
            ("Kestrel", None, None, None)]


def test_downgrading_drops_the_columns(empty_database: str) -> None:
    this, before = revision_named("people_removed")
    command.upgrade(alembic_config(empty_database), this)
    assert columns(empty_database) >= ADDED
    command.downgrade(alembic_config(empty_database), before)
    assert not columns(empty_database) & ADDED
