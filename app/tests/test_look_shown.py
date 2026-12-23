"""A finished look (`ashley.tools.look_into`) on the board and its card, through the real app and database: listed as done
until she tells it, then gone, and the card's last check says what it found and whether it was told."""

import asyncio

from ashley.conversations.quiet import QUIET
from ashley.db.pool import PoolDatabase
from ashley.errands.postgres import PostgresErrands
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, scalar
from fastapi.testclient import TestClient
from test_errand_card_route import answer, read, three
from test_work_route import BRIEF, World, client as client, got, world as world

FOUND = "Three fit; the second is cheapest."


def finding(w: World, last: int) -> None:
    """Held for Alana as what the look whose last check is `last` found, as the store keeps it."""
    async def go() -> None:
        db = PoolDatabase(w.url, connect_timeout_s=5.0)
        await db.open()
        try:
            assert await PostgresErrands(db).look_failed(w.alana, last, FOUND)
        finally:
            await db.close()

    asyncio.run(go())


def tell(w: World) -> None:
    scalar(w.url, "WITH u AS (UPDATE errands SET told_at = now(), told_conversation_id = %s RETURNING 1) "
                  "SELECT count(*) FROM u", (w.conversation,))


def finished_look(w: World) -> tuple[int, int, int]:
    checks = three(w)
    scalar(w.url, "WITH u AS (UPDATE wakes SET route = 'next_reply', settled_at = coalesce(settled_at, now()), "
                  "outcome = coalesce(outcome, 'turn') RETURNING 1) SELECT count(*) FROM u")
    answer(w, checks[-1], [], QUIET)
    finding(w, checks[-1])
    return checks


def test_a_finished_look_is_on_the_board_as_done_until_it_is_told(world: World, client: TestClient) -> None:
    first, _, last = finished_look(world)
    (item,) = got(client).entries
    assert (item.kind, item.id, item.errand_id, item.state, item.title) == ("open_errand", last, first, "done", BRIEF)
    tell(world)
    assert got(client).entries == []


def test_the_card_shows_what_a_look_found_and_then_that_it_was_told(world: World, client: TestClient) -> None:
    first, _, _ = finished_look(world)
    card = read(client, "open_errand", first)
    assert [c.finding for c in card.errand_checks] == [None, None, FOUND]
    last = card.errand_checks[-1]
    assert (last.told, last.judged_quiet, card.told_at) == (False, False, None)
    tell(world)
    card = read(client, "open_errand", first)
    assert (card.errand_checks[-1].finding, card.errand_checks[-1].told) == (FOUND, True)
    assert card.told_at is not None
