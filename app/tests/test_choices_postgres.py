"""The answers her turn offered (`NewTurn.choices`) over a real database: kept with her turn and read back equal and in
order, none on a turn stored without any, and refused on a turn that is not hers, by the code and by the database."""

from typing import Any

import pytest
from ashley.conversations.model import Author, NewTurn
from contract.conversations_support import db_url as db_url, household, migrated_template as migrated_template
from contract.conversations_support import person, run, scalar, service

CHOICES = ("Tue 4:30", "Thu 9:00")
NOT_HERS: tuple[Author, ...] = ("person", "household")
XFAIL = pytest.mark.xfail(strict=True, reason="turns.choices is not built yet (#403)")


def offering(author: Author, text: str, **kw: Any) -> NewTurn:
    return NewTurn(author, text, **{**kw, "choices": CHOICES})


@XFAIL
def test_her_turn_reads_back_with_the_choices_it_offered_in_order(db_url: str) -> None:
    home = household(db_url)
    who = person(db_url, home)

    async def scenario() -> None:
        async with service(db_url) as conversations:
            started = await conversations.start(home, "chat", [who])
            said = await conversations.add_turn(started.id, NewTurn("person", "book the dentist", who))
            kept = await conversations.add_turn(started.id, offering("ashley", "Tue 4:30 or Thu 9:00?", answers=said.id))
            plain = await conversations.add_turn(started.id, NewTurn("ashley", "Booked.", answers=said.id))
            found = await conversations.get(started.id)
            assert found is not None
            read = {t.id: getattr(t, "choices") for t in found.turns}
            assert read == {said.id: (), kept.id: CHOICES, plain.id: ()}

    run(scenario())


@XFAIL
def test_a_turn_that_is_not_hers_cannot_offer_choices(db_url: str) -> None:
    home = household(db_url)
    who = person(db_url, home)

    async def scenario() -> None:
        async with service(db_url) as conversations:
            started = await conversations.start(home, "chat", [who])
            for author in NOT_HERS:
                with pytest.raises(ValueError):
                    await conversations.add_turn(started.id, offering(author, "hi"))

    run(scenario())
    assert scalar(db_url, "SELECT count(*) FROM turns") == 0


@XFAIL
def test_the_database_itself_refuses_choices_on_a_turn_that_is_not_hers(db_url: str) -> None:
    home = household(db_url)
    who = person(db_url, home)

    async def scenario() -> None:
        async with service(db_url) as conversations:
            await conversations.start(home, "chat", [who])

    run(scenario())
    with pytest.raises(Exception, match="turns_choices_hers"):
        scalar(db_url, "INSERT INTO turns (conversation_id, household_id, author, text, choices) "
                       "SELECT id, household_id, 'person', 'x', '[\"Tue 4:30\"]'::jsonb FROM conversations RETURNING id")
