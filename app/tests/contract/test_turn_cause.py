"""A turn of the household keeps the record that started it (`NewTurn.cause`), read back whole, and `turns_by_id` reads
turns by id across conversations within the household. Only a turn of the household takes a cause."""

import pytest
from ashley.cause import Cause
from ashley.conversations.model import NewTurn
from contract.conversations_support import household, person, run, scalar, service
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template


def test_a_household_turn_keeps_its_cause_and_a_person_turn_refuses_one(db_url: str) -> None:
    home = household(db_url)
    alana = person(db_url, home, "Alana")

    async def scenario() -> None:
        async with service(db_url) as conversations:
            talk = await conversations.start(home, "chat", [alana])
            woke = await conversations.add_turn(talk.id, NewTurn("household", "a reminder", heard="private", owner_id=alana,
                                                                 cause=Cause("reminder", 41)))
            plain = await conversations.add_turn(talk.id, NewTurn("household", "an old one", heard="private", owner_id=alana))
            assert (woke.cause, plain.cause) == (Cause("reminder", 41), None)
            read = await conversations.get(talk.id)
            assert read is not None and [t.cause for t in read.turns] == [Cause("reminder", 41), None]
            with pytest.raises(ValueError):
                await conversations.add_turn(talk.id, NewTurn("person", "hi", alana, cause=Cause("bench", 3)))

    run(scenario())
    assert scalar(db_url, "SELECT count(*) FROM turns") == 2


def test_turns_by_id_reads_the_households_own_across_conversations(db_url: str) -> None:
    homes = [household(db_url, "one"), household(db_url, "two")]
    people = [person(db_url, h) for h in homes]

    async def scenario() -> None:
        async with service(db_url) as conversations:
            ids: list[int] = []
            for home, who in zip(homes, people):
                talk = await conversations.start(home, "chat", [who])
                ids.append((await conversations.add_turn(talk.id, NewTurn("person", f"hi {home}", who, "shared"))).id)
            second = await conversations.start(homes[0], "chat", [people[0]])
            ids.append((await conversations.add_turn(second.id, NewTurn("person", "again", people[0], "shared"))).id)
            found = await conversations.turns_by_id(homes[0], ids)
            assert [t.id for t in found] == [ids[0], ids[2]]
            assert await conversations.turns_by_id(homes[0], []) == ()
            assert await conversations.turns_by_id(homes[0], [99999]) == ()

    run(scenario())
