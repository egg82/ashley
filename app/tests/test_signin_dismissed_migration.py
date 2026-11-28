"""The migration that adds `signin_unmapped.dismissed_at`, found by its name so a renumber changes nothing: refused
sign-ins already kept stay waiting (not dismissed) with their data intact, and downgrading drops the column."""

import psycopg
from alembic import command
from ashley.db.migrate import alembic_config
from contract.conversations_support import scalar
from test_proposals_migration import revision_named


def columns(url: str) -> set[str]:
    with psycopg.connect(url) as conn:
        rows = conn.execute("SELECT column_name FROM information_schema.columns "
                            "WHERE table_name = 'signin_unmapped'").fetchall()
    return {r[0] for r in rows}


def test_kept_refusals_come_across_still_waiting(empty_database: str) -> None:
    this, before = revision_named("signin_dismissed")
    command.upgrade(alembic_config(empty_database), before)
    assert "dismissed_at" not in columns(empty_database)
    scalar(empty_database, "INSERT INTO signin_unmapped (system, external_id, username) VALUES ('oidc', 'sub-k', 'kestrel') "
                           "RETURNING 1")
    command.upgrade(alembic_config(empty_database), this)
    with psycopg.connect(empty_database) as conn:
        assert conn.execute("SELECT external_id, username, dismissed_at FROM signin_unmapped").fetchall() == [
            ("sub-k", "kestrel", None)]


def test_downgrading_drops_the_column(empty_database: str) -> None:
    this, before = revision_named("signin_dismissed")
    command.upgrade(alembic_config(empty_database), this)
    assert "dismissed_at" in columns(empty_database)
    command.downgrade(alembic_config(empty_database), before)
    assert "dismissed_at" not in columns(empty_database)
