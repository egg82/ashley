"""An errand card's `question`: the choices her answer to one of its checks offered, with her line as written, while that
answer is still the newest thing in the person's conversations. A later line anywhere (their answer typed elsewhere, or
the next check) takes it off; an answer offering no choices puts none up. Code decides from fields, never from her words."""

import asyncio
from typing import Any

import pytest
from ashley.api.errand_card_models import ErrandCard
from ashley.conversations.model import NewTurn
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, service
from fastapi.testclient import TestClient
from test_errand_card_route import card_url, three
from test_work_route import World, client as client, world as world

ASKS = "Tue 4:30 or Thu 9:00?"
CHOICES = ("Tue 4:30", "Thu 9:00")
XFAIL = pytest.mark.xfail(strict=True, reason="ErrandCard.question is not built yet (#403)")


def checked(w: World, wake_id: int, text: str, choices: tuple[str, ...]) -> int:
    """Check `wake_id`'s household turn and her answer to it, offering `choices`, in a conversation of the person's; its id."""
    async def go() -> int:
        async with service(w.url) as conversations:
            talk = await conversations.start(w.home, "chat", [w.alana])
            asked = await conversations.add_turn(talk.id, NewTurn("household", "Errand check", source=f"wake:{wake_id}"))
            await conversations.add_turn(talk.id, NewTurn("ashley", text, answers=asked.id, **{"choices": choices}))
            return talk.id
    return asyncio.run(go())


def said_elsewhere(w: World, text: str) -> None:
    async def go() -> None:
        async with service(w.url) as conversations:
            talk = await conversations.start(w.home, "chat", [w.alana])
            await conversations.add_turn(talk.id, NewTurn("person", text, w.alana))
    asyncio.run(go())


def question(client: TestClient, first: int) -> Any:
    r = client.get(card_url("open_errand", first))
    assert r.status_code == 200, r.text
    return getattr(ErrandCard.model_validate(r.json()), "question")


@XFAIL
def test_a_checks_question_waits_on_its_card_with_her_line_and_its_choices(world: World, client: TestClient) -> None:
    first, second, _ = three(world)
    checked(world, second, ASKS, CHOICES)
    got = question(client, first)
    assert got is not None and (got.text, got.choices) == (ASKS, list(CHOICES))


@XFAIL
def test_the_person_answering_anywhere_takes_the_question_off(world: World, client: TestClient) -> None:
    first, second, _ = three(world)
    checked(world, second, ASKS, CHOICES)
    said_elsewhere(world, "Thursday")
    assert question(client, first) is None


@XFAIL
def test_a_later_checks_answer_takes_an_earlier_question_off(world: World, client: TestClient) -> None:
    first, second, _ = three(world)
    checked(world, first, ASKS, CHOICES)
    checked(world, second, "The lights are set.", ())
    assert question(client, first) is None


@XFAIL
def test_an_answer_offering_no_choices_asks_nothing_on_the_card(world: World, client: TestClient) -> None:
    first, second, _ = three(world)
    checked(world, second, "Want me to move the alarm too?", ())
    assert question(client, first) is None
