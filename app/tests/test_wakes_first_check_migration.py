"""The migration that adds `wakes.first_check`, found by its name so a renumber changes nothing: every reminder
occurrence comes across naming the first check of its chain of `follows`, and a detection wake names none."""

import psycopg
from alembic import command
from ashley.db.migrate import alembic_config
from contract.conversations_support import scalar
from test_proposals_migration import revision_named


def wake(url: str, home: int, person: int, follows: int | None = None) -> int:
    return int(scalar(url, "INSERT INTO wakes (household_id, kind, event_id, event, at, due_at, person_id, made_by, brief, "
                           "ends_at, follows) SELECT %s, 'reminder', gen_random_uuid()::text, 'x', now(), now(), %s, %s, 'b', "
                           "CASE WHEN %s::bigint IS NOT NULL THEN now() + interval '1 day' END, %s::bigint RETURNING id",
                      (home, person, person, follows, follows)))


def test_each_check_comes_across_naming_the_first_of_its_chain(empty_database: str) -> None:
    this, before = revision_named("wakes_first_check")
    command.upgrade(alembic_config(empty_database), before)
    url = empty_database
    home = int(scalar(url, "INSERT INTO households (name) VALUES ('Willow') RETURNING id"))
    alana = int(scalar(url, "INSERT INTO people (household_id, name) VALUES (%s, 'Alana') RETURNING id", (home,)))
    first = wake(url, home, alana)
    second = wake(url, home, alana, first)
    third = wake(url, home, alana, second)
    lone = wake(url, home, alana)
    house = int(scalar(url, "INSERT INTO wakes (household_id, kind, event_id, event, at, changes) "
                            "VALUES (%s, 'detection', 'cam-1', 'ring', now(), '{\"camera\": \"c1\"}'::jsonb) RETURNING id", (home,)))
    command.upgrade(alembic_config(url), this)
    with psycopg.connect(url) as conn:
        got = {int(r[0]): r[1] for r in conn.execute("SELECT id, first_check FROM wakes").fetchall()}
    assert got == {first: first, second: first, third: first, lone: lone, house: None}


def test_downgrading_drops_the_column(empty_database: str) -> None:
    this, before = revision_named("wakes_first_check")
    command.upgrade(alembic_config(empty_database), this)
    command.downgrade(alembic_config(empty_database), before)
    assert scalar(empty_database, "SELECT count(*) FROM information_schema.columns WHERE table_name = 'wakes' "
                                  "AND column_name = 'first_check'") == 0
