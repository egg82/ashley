"""What she assumed on an errand's card, through the real app and a real database: `GET /api/work/errands/open_errand/{id}`
carries `assumed` with `assumed_confirmed_at` null until `POST /api/work/errands/open_errand/{id}/confirm`, which only the
errand's own person can do (anyone else gets the same 404 as for an id that does not exist), answers with the card,
says `nothing_assumed` (409) for an errand that assumed nothing, and logs no word of either."""

import asyncio
import json
import logging
from datetime import UTC, datetime, timedelta

import pytest
from ashley.api.errand_card_models import ErrandCard
from ashley.senses.wakes import Reminder
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from fastapi.testclient import TestClient
from httpx import Response
from test_wakes_postgres import store
from test_work_route import BRIEF, World, client as client, world as world

PENDING = pytest.mark.xfail(strict=True, reason="assumed is not built yet (#141, landing step 7)")
SAID, TAKEN = "next week", "Mon 30 Nov – Fri 4 Dec"


def an_errand(w: World, who: int, assumed: bool = True) -> int:
    from ashley.senses.assumed import Assumed  # not there until it is built

    due = datetime.now(UTC) + timedelta(hours=1)
    reminder = Reminder(w.home, who, who, BRIEF, due, None, ends_at=due + timedelta(hours=48),
                        assumed=(Assumed(SAID, TAKEN), Assumed("the usual practice", "Riverside Dental")) if assumed else ())

    async def go() -> int:
        async with store(w.url) as wakes:
            return await wakes.schedule(reminder)
    return asyncio.run(go())


def card(client: TestClient, errand_id: int) -> ErrandCard:
    r = client.get(f"/api/work/errands/open_errand/{errand_id}")
    assert r.status_code == 200, r.text
    return ErrandCard.model_validate(r.json())


def confirm(client: TestClient, errand_id: int) -> Response:
    return client.post(f"/api/work/errands/open_errand/{errand_id}/confirm")


@PENDING
def test_the_card_shows_what_she_assumed_unconfirmed_until_its_person_confirms(world: World, client: TestClient,
                                                                              caplog: pytest.LogCaptureFixture) -> None:
    first = an_errand(world, world.alana)
    before = card(client, first)
    assert [(a.said, a.taken_as) for a in before.assumed] == [(SAID, TAKEN), ("the usual practice", "Riverside Dental")]
    assert before.assumed_confirmed_at is None
    with caplog.at_level(logging.INFO):
        r = confirm(client, first)
    assert r.status_code == 200, r.text
    answered = ErrandCard.model_validate(r.json())
    assert answered.assumed_confirmed_at is not None and answered.assumed == before.assumed
    assert card(client, first).assumed_confirmed_at == answered.assumed_confirmed_at
    assert "work.errand_confirmed" in caplog.text and SAID not in caplog.text and TAKEN not in caplog.text
    again = ErrandCard.model_validate(confirm(client, first).json())
    assert again.assumed_confirmed_at == answered.assumed_confirmed_at


@PENDING
def test_anothers_errand_and_an_unknown_one_are_the_same_404_and_confirm_nothing(world: World, client: TestClient) -> None:
    theirs = an_errand(world, world.sam)
    refused = [confirm(client, theirs), confirm(client, 987654)]
    assert [r.status_code for r in refused] == [404, 404]
    assert len({json.dumps(r.json(), sort_keys=True) for r in refused}) == 1 and refused[0].json()["code"] == "not_found"

    async def stamps() -> list[datetime | None]:
        async with store(world.url) as wakes:
            return [c.assumed_confirmed_at for c in await wakes.errand_checks(world.home, world.sam, theirs)]
    assert asyncio.run(stamps()) == [None]


@PENDING
def test_an_errand_that_assumed_nothing_has_nothing_to_confirm(world: World, client: TestClient) -> None:
    plain = an_errand(world, world.alana, assumed=False)
    assert card(client, plain).assumed == []
    r = confirm(client, plain)
    assert r.status_code == 409 and r.json()["code"] == "nothing_assumed"


@PENDING
def test_signed_out_is_401(world: World, client: TestClient) -> None:
    first = an_errand(world, world.alana)
    client.cookies.clear()
    assert confirm(client, first).status_code == 401
