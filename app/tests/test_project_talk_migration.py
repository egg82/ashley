"""The migration that makes a project's talk from before chats a chat of it: one chat a project, holding every
conversation its owner took part in on the project's thread, and nothing else; the downgrade takes back what it made."""

import psycopg
from alembic import command
from ashley.db.migrate import alembic_config
from contract.conversations_support import scalar
from test_proposals_migration import revision_named


class Home:
    def __init__(self, url: str) -> None:
        self.url = url
        self.id = int(scalar(url, "INSERT INTO households (name) VALUES ('Willow') RETURNING id"))
        self.alana = self.person("Alana")

    def person(self, name: str) -> int:
        return int(scalar(self.url, "INSERT INTO people (household_id, name) VALUES (%s, %s) RETURNING id", (self.id, name)))

    def bench(self, title: str, owner: int | None, listed: bool = True) -> int:
        return int(scalar(self.url, "INSERT INTO benches (household_id, owner_id, title, listed) VALUES (%s, %s, %s, %s) "
                                    "RETURNING id", (self.id, owner, title, listed)))

    def talk(self, thread: str, person: int, eval: bool = False, turns: int = 1, day: int = 1) -> int:
        made = int(scalar(self.url, "INSERT INTO conversations (household_id, kind, thread, eval, started_at) VALUES "
                                    "(%s, 'brainstorm', %s, %s, make_timestamptz(2026, 11, %s, 9, 0, 0)) RETURNING id",
                          (self.id, thread, eval, day)))
        with psycopg.connect(self.url) as conn:
            conn.execute("INSERT INTO conversation_participants (conversation_id, person_id, household_id) VALUES (%s, %s, %s)",
                         (made, person, self.id))
            for _ in range(turns):
                conn.execute("INSERT INTO turns (conversation_id, household_id, author, speaker_id, text) "
                             "VALUES (%s, %s, 'person', %s, 'hello')", (made, self.id, person))
        return made

    def chats(self) -> list[tuple[int, int, str, int]]:
        with psycopg.connect(self.url) as conn:
            return [(int(r[0]), int(r[1]), str(r[2]), int(r[3])) for r in conn.execute(
                "SELECT id, owner_id, title, extract(day FROM created_at) FROM chats ORDER BY bench_id").fetchall()]

    def chat_of(self, conversation: int) -> int | None:
        found = scalar(self.url, "SELECT chat_id FROM conversations WHERE id = %s", (conversation,))
        return None if found is None else int(found)


def test_a_projects_talk_becomes_one_chat_of_it(empty_database: str) -> None:
    this, before = revision_named("project_talk")
    command.upgrade(alembic_config(empty_database), before)
    home = Home(empty_database)
    shelf, plain = home.bench("Shelf", home.alana), home.bench("Quiet", home.alana)
    later, first = home.talk(f"bench:{shelf}", home.alana, day=9), home.talk(f"bench:{shelf}", home.alana, day=3)
    stream = home.talk(f"person:{home.alana}:web", home.alana)
    command.upgrade(alembic_config(empty_database), this)
    [(chat, owner, title, day)] = home.chats()
    assert (owner, title, day) == (home.alana, "Shelf", 3)
    assert [home.chat_of(c) for c in (later, first, stream)] == [chat, chat, None]
    assert scalar(empty_database, "SELECT bench_id FROM chats WHERE id = %s", (chat,)) == shelf != plain


def test_what_is_not_a_projects_own_talk_is_left(empty_database: str) -> None:
    this, before = revision_named("project_talk")
    command.upgrade(alembic_config(empty_database), before)
    home = Home(empty_database)
    ben = home.person("Ben")
    left = [home.talk(f"bench:{home.bench('Shelf', home.alana)}", home.alana, eval=True),
            home.talk(f"bench:{home.bench('Shelf', home.alana)}", ben),
            home.talk(f"bench:{home.bench('Shelf', home.alana)}", home.alana, turns=0),
            home.talk(f"bench:{home.bench('Shelf', home.alana, listed=False)}", home.alana),
            home.talk("bench:999999", home.alana)]
    command.upgrade(alembic_config(empty_database), this)
    assert home.chats() == []
    assert [home.chat_of(c) for c in left] == [None] * 5


def test_the_downgrade_takes_back_the_chats_it_made(empty_database: str) -> None:
    this, before = revision_named("project_talk")
    command.upgrade(alembic_config(empty_database), before)
    home = Home(empty_database)
    old, grown = home.bench("Old", home.alana), home.bench("Grown", home.alana)
    talks = [home.talk(f"bench:{old}", home.alana), home.talk(f"bench:{grown}", home.alana)]
    command.upgrade(alembic_config(empty_database), this)
    kept = home.chat_of(talks[1])
    since = home.talk(f"chat:{kept}", home.alana)
    with psycopg.connect(empty_database) as conn:
        conn.execute("UPDATE conversations SET chat_id = %s WHERE id = %s", (kept, since))
    command.downgrade(alembic_config(empty_database), before)
    assert [home.chat_of(c) for c in talks] == [None, None]
    assert [c[0] for c in home.chats()] == [kept] == [home.chat_of(since)]
