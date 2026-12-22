"""The migration that adds chats, found by its name so a renumber changes nothing: a conversation from before names
no chat and a bench from before stays listed; a chat's references carry its household, so a conversation of one
household cannot name another's chat; downgrading drops the table and both columns."""

import psycopg
import pytest
from alembic import command
from ashley.db.migrate import alembic_config
from contract.conversations_support import scalar
from test_proposals_migration import revision_named


def test_rows_from_before_name_no_chat_and_stay_listed(empty_database: str) -> None:
    this, before = revision_named("chats")
    url = empty_database
    command.upgrade(alembic_config(url), before)
    home = int(scalar(url, "INSERT INTO households (name) VALUES ('Willow') RETURNING id"))
    alana = int(scalar(url, "INSERT INTO people (household_id, name) VALUES (%s, 'Alana') RETURNING id", (home,)))
    talk = int(scalar(url, "INSERT INTO conversations (household_id, kind) VALUES (%s, 'chat') RETURNING id", (home,)))
    desk = int(scalar(url, "INSERT INTO benches (household_id, owner_id, title) VALUES (%s, %s, 'desk') RETURNING id",
                      (home, alana)))
    command.upgrade(alembic_config(url), this)
    assert scalar(url, "SELECT chat_id IS NULL FROM conversations WHERE id = %s", (talk,)) is True
    assert scalar(url, "SELECT listed FROM benches WHERE id = %s", (desk,)) is True


def test_a_conversation_cannot_name_another_households_chat(empty_database: str) -> None:
    this, _ = revision_named("chats")
    url = empty_database
    command.upgrade(alembic_config(url), this)
    home = int(scalar(url, "INSERT INTO households (name) VALUES ('Willow') RETURNING id"))
    other = int(scalar(url, "INSERT INTO households (name) VALUES ('Oak') RETURNING id"))
    alana = int(scalar(url, "INSERT INTO people (household_id, name) VALUES (%s, 'Alana') RETURNING id", (home,)))
    chat = int(scalar(url, "INSERT INTO chats (household_id, owner_id, title) VALUES (%s, %s, 'Plans') RETURNING id",
                      (home, alana)))
    mine = int(scalar(url, "INSERT INTO conversations (household_id, kind, chat_id) VALUES (%s, 'chat', %s) RETURNING id",
                      (home, chat)))
    assert mine > 0
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        scalar(url, "INSERT INTO conversations (household_id, kind, chat_id) VALUES (%s, 'chat', %s) RETURNING id",
               (other, chat))
    with pytest.raises(psycopg.errors.CheckViolation):
        scalar(url, "INSERT INTO chats (household_id, owner_id, title) VALUES (%s, %s, ' ') RETURNING id", (home, alana))


def test_downgrading_drops_the_table_and_columns(empty_database: str) -> None:
    this, before = revision_named("chats")
    command.upgrade(alembic_config(empty_database), this)
    command.downgrade(alembic_config(empty_database), before)
    assert scalar(empty_database, "SELECT count(*) FROM information_schema.columns WHERE (table_name, column_name) "
                                  "IN (('conversations', 'chat_id'), ('benches', 'listed'))") == 0
    assert scalar(empty_database, "SELECT to_regclass('chats') IS NULL") is True
