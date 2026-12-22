"""The pin and box columns go, and the downgrade puts back the table as it was, checks included."""

import psycopg
from alembic import command
from ashley.db.migrate import alembic_config
from test_proposals_migration import revision_named

GONE = {"pin_x", "pin_y", "box_w", "box_h"}


def shape(url: str) -> tuple[set[tuple[str, str, str]], list[str]]:
    with psycopg.connect(url) as conn:
        columns = conn.execute("SELECT column_name, data_type, is_nullable FROM information_schema.columns "
                               "WHERE table_name = 'bench_pieces'").fetchall()
        checks = conn.execute("SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                              "WHERE conrelid = 'bench_pieces'::regclass AND contype = 'c'").fetchall()
    return {(c[0], c[1], c[2]) for c in columns}, sorted(str(c[0]) for c in checks)


def test_the_columns_go_and_the_downgrade_restores_them(empty_database: str) -> None:
    this, before = revision_named("drop_bench_pins")
    command.upgrade(alembic_config(empty_database), before)
    was = shape(empty_database)
    assert {name for name, _, _ in was[0]} >= GONE
    command.upgrade(alembic_config(empty_database), this)
    assert {name for name, _, _ in shape(empty_database)[0]} == {name for name, _, _ in was[0]} - GONE
    command.downgrade(alembic_config(empty_database), before)
    assert shape(empty_database) == was
