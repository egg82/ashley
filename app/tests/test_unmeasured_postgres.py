"""The figures nothing measured (`NewTurn.unmeasured`) over a real database: kept with her turn and read back equal and
in order, none on a turn stored without any or by a writer from before the column, and refused on a turn that is not
hers, by the code and by the database."""

from typing import Any

import pytest
from ashley.conversations.model import Author, NewTurn
from contract.conversations_support import db_url as db_url, household, migrated_template as migrated_template
from contract.conversations_support import person, run, scalar, service

FIGURES = ("500 to 650 feet", "240 °C")
NOT_HERS: tuple[Author, ...] = ("person", "household")


def stating(author: Author, text: str, **kw: Any) -> NewTurn:
    return NewTurn(author, text, **kw, unmeasured=FIGURES)


def test_her_turn_reads_back_with_its_figures_in_order(db_url: str) -> None:
    home = household(db_url)
    who = person(db_url, home)

    async def scenario() -> None:
        async with service(db_url) as conversations:
            started = await conversations.start(home, "chat", [who])
            said = await conversations.add_turn(started.id, NewTurn("person", "how big", who))
            kept = await conversations.add_turn(started.id, stating("ashley", "About 500 to 650 feet.", answers=said.id))
            plain = await conversations.add_turn(started.id, NewTurn("ashley", "Done.", answers=said.id))
            found = await conversations.get(started.id)
            assert found is not None
            read = {t.id: t.unmeasured for t in found.turns}
            assert read == {said.id: (), kept.id: FIGURES, plain.id: ()}

    run(scenario())


def test_a_turn_that_is_not_hers_cannot_list_figures(db_url: str) -> None:
    home = household(db_url)
    who = person(db_url, home)

    async def scenario() -> None:
        async with service(db_url) as conversations:
            started = await conversations.start(home, "chat", [who])
            for author in NOT_HERS:
                with pytest.raises(ValueError):
                    await conversations.add_turn(started.id, stating(author, "hi"))

    run(scenario())
    assert scalar(db_url, "SELECT count(*) FROM turns") == 0


def test_the_database_itself_defaults_the_column_and_refuses_figures_on_a_turn_that_is_not_hers(db_url: str) -> None:
    home = household(db_url)
    who = person(db_url, home)

    async def scenario() -> None:
        async with service(db_url) as conversations:
            await conversations.start(home, "chat", [who])

    run(scenario())
    insert = "INSERT INTO turns (conversation_id, household_id, author, text{}) SELECT id, household_id, {} FROM conversations RETURNING {}"
    assert scalar(db_url, insert.format("", "'ashley', 'x'", "unmeasured")) == []
    with pytest.raises(Exception, match="turns_unmeasured_hers"):
        scalar(db_url, insert.format(", unmeasured", "'person', 'x', '[\"5 m\"]'::jsonb", "id"))
