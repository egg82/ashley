"""The migration that keeps approvals per connection, found by its name so a renumber changes nothing: a person's stored
choice on a kind that goes through a connection is copied to each connection of that kind they hold; a household's
connection takes the stricter side of its people and the person's row is deleted; a kind with no connection stays the
person's own; and downgrading keeps the person rows. Each is read back from the tables at the revision under test."""

import psycopg
from alembic import command
from ashley.db.migrate import alembic_config
from contract.conversations_support import scalar
from test_proposals_migration import revision_named


def seed(url: str) -> dict[str, int]:
    h = int(scalar(url, "INSERT INTO households (name) VALUES ('home') RETURNING id"))
    other = int(scalar(url, "INSERT INTO households (name) VALUES ('next') RETURNING id"))
    made = {"home": h, "next": other}
    for name, household in (("ana", h), ("ben", h), ("kit", other)):
        made[name] = int(scalar(url, "INSERT INTO people (household_id, name) VALUES (%s, %s) RETURNING id",
                                (household, name)))
    connections = (("ha", h, "home_assistant", None), ("ana_mail", h, "google", "ana"), ("ben_mail", h, "google", "ben"),
                   ("house_mail", h, "proton", None), ("bambu", h, "bambuddy", None), ("ana_git", h, "gitlab", "ana"),
                   ("next_ha", other, "home_assistant", None))
    for name, household, kind, holder in connections:
        made[name] = int(scalar(
            url, "INSERT INTO connections (household_id, kind, label, base_url, secret, person_id) "
            "VALUES (%s, %s, %s, 'http://x.test', 'x', %s) RETURNING id", (household, kind, name, made.get(holder or ""))))
    return made


def choose(url: str, made: dict[str, int], person: str, kind: str, value: str) -> None:
    household = made["next"] if person == "kit" else made["home"]
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("INSERT INTO trust_revisions (household_id, person_id, version) VALUES (%s, %s, 1) "
                     "ON CONFLICT DO NOTHING", (household, made[person]))
        conn.execute("INSERT INTO trust_settings (household_id, person_id, kind, value) VALUES (%s, %s, %s, %s)",
                     (household, made[person], kind, value))


def rows(url: str) -> dict[tuple[str, str], str]:
    """Each stored row as (owner, kind) -> value; the owner is a connection's id or a person's, as a word."""
    with psycopg.connect(url) as conn:
        return {(("c" if c else "p") + str(c or p), k): v for p, c, k, v in conn.execute(
            "SELECT person_id, connection_id, kind, value FROM trust_settings").fetchall()}


def migrate(url: str, choices: list[tuple[str, str, str]]) -> tuple[dict[str, int], dict[tuple[str, str], str]]:
    this, before = revision_named("trust_by_connection")
    command.upgrade(alembic_config(url), before)
    made = seed(url)
    for person, kind, value in choices:
        choose(url, made, person, kind, value)
    command.upgrade(alembic_config(url), this)
    return made, rows(url)


def test_a_persons_choice_goes_to_the_connections_they_hold_and_a_household_one_takes_the_stricter_side(
        empty_database: str) -> None:
    made, got = migrate(empty_database, [("ana", "lists", "offer"), ("ben", "lists", "act"), ("ana", "house_setup", "offer"),
                                         ("ana", "messages", "act"), ("ben", "printing", "offer"),
                                         ("ana", "reminders", "offer")])
    def c(name: str) -> str:
        return f"c{made[name]}"

    assert got == {
        (c("ha"), "lists"): "offer", (c("ha"), "house_setup"): "offer",
        (c("ana_mail"), "messages"): "act",
        (c("bambu"), "printing"): "offer",
        (f"p{made['ana']}", "reminders"): "offer",
    }, "one person's offer is the household connection's; the person's own rows for these kinds are gone"


def test_the_household_mailbox_asks_first_unless_every_person_took_the_ask_off(empty_database: str) -> None:
    made, got = migrate(empty_database, [("ana", "messages", "act")])
    assert (f"c{made['house_mail']}", "messages") not in got, "one of two people said act, so it keeps its default of asks"


def test_the_household_mailbox_is_open_when_every_person_took_the_ask_off(empty_database: str) -> None:
    made, got = migrate(empty_database, [("ana", "messages", "act"), ("ben", "messages", "act")])
    assert got[(f"c{made['house_mail']}", "messages")] == "act"


def test_another_households_people_and_connections_are_left_alone(empty_database: str) -> None:
    made, got = migrate(empty_database, [("kit", "lists", "offer")])
    assert (f"c{made['ha']}", "lists") not in got, "kit's offer is not the home's"
    assert got[(f"c{made['next_ha']}", "lists")] == "offer"


def test_downgrading_keeps_the_persons_own_rows_and_drops_the_connections(empty_database: str) -> None:
    this, before = revision_named("trust_by_connection")
    made, _ = migrate(empty_database, [("ana", "reminders", "offer"), ("ana", "lists", "offer")])
    command.downgrade(alembic_config(empty_database), before)
    with psycopg.connect(empty_database) as conn:
        assert conn.execute("SELECT person_id, kind, value FROM trust_settings").fetchall() == [
            (made["ana"], "reminders", "offer")]
        assert "connection_id" not in {r[0] for r in conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'trust_settings'").fetchall()}
    command.upgrade(alembic_config(empty_database), this)
