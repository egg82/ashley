"""`GET /api/trust` and `PUT /api/trust` through the real app: the kinds that go through no connection (reminders) served
with what is in force, a choice stored under a revision for the signed-in person only, a kind that is kept on a connection
refused here, refusals in the words the route declares with nothing stored, and the store unreadable as
`TrustUnavailable`. A connection's approvals are `contract/test_contract_trust_by_connection.py`."""

import asyncio
from typing import Any

import psycopg
import pytest
from ashley.api.trust_models import TrustRefused, TrustSettings
from ashley.people import admin
from ashley.trust.postgres import PostgresTrust
from ashley.trust.scope import Scope
from ashley.trust.trust import TrustUnavailable
from contract.contract_support import down_database, unreachable_conninfo
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from fastapi.testclient import TestClient
from oauth_home_support import ORIGIN, Home, as_, client as client, google as google, home as home

URL = "/api/trust"


def put(client: TestClient, revision: int, rows: list[dict[str, Any]], headers: dict[str, str] | None = ORIGIN):
    return client.put(URL, json={"revision": revision, "picks": rows}, headers=headers)


def read(client: TestClient) -> TrustSettings:
    got = client.get(URL)
    assert got.status_code == 200, got.text
    return TrustSettings.model_validate(got.json())


def values(body: TrustSettings) -> dict[str, tuple[str, str | None]]:
    return {r.kind: (r.value, r.locked) for r in body.rows}


def stored(url: str) -> list[tuple[int, int, str, str]]:
    with psycopg.connect(url) as conn:
        return [tuple(r) for r in conn.execute(
            "SELECT household_id, person_id, kind, value FROM trust_settings WHERE connection_id IS NULL "
            "ORDER BY person_id, kind").fetchall()]


def logged(url: str) -> list[tuple[int, str, str | None, str | None]]:
    with psycopg.connect(url) as conn:
        return [tuple(r) for r in conn.execute(
            "SELECT person_id, kind, before, after FROM trust_settings_log ORDER BY id").fetchall()]


def test_a_person_who_set_nothing_sees_the_kinds_with_no_connection_in_force(client: TestClient) -> None:
    body = read(client)
    assert body.revision == 0 and body.updated_at is None and body.connection_id is None
    assert values(body) == {"reminders": ("act", None)}
    assert all(r.label and r.can_loosen for r in body.rows)


def test_a_choice_is_stored_for_the_person_under_a_revision_and_set_back_deletes_it(client: TestClient, home: Home,
                                                                                    db_url: str) -> None:
    wrote = put(client, 0, [{"kind": "reminders", "value": "offer"}])
    assert wrote.status_code == 200, wrote.text
    body = TrustSettings.model_validate(wrote.json())
    assert body.revision == 1 and body.updated_at is not None and values(body)["reminders"] == ("offer", None)
    assert values(read(client))["reminders"] == ("offer", None)
    assert stored(db_url) == [(home.household, home.alana, "reminders", "offer")]
    back = put(client, 1, [{"kind": "reminders", "value": "act"}])
    assert back.status_code == 200 and TrustSettings.model_validate(back.json()).revision == 2
    assert stored(db_url) == [] and values(read(client))["reminders"] == ("act", None), "an act equal to unset is not stored"
    assert logged(db_url) == [(home.alana, "reminders", None, "offer"), (home.alana, "reminders", "offer", None)]


def test_a_stale_revision_is_409_and_stores_nothing(client: TestClient, db_url: str) -> None:
    assert put(client, 0, [{"kind": "reminders", "value": "offer"}]).status_code == 200
    stale = put(client, 0, [])
    assert stale.status_code == 409 and stale.json()["code"] == "version_conflict"
    assert [r[2] for r in stored(db_url)] == ["reminders"]


@pytest.mark.parametrize("kind", ["lists", "messages", "money", "house_setup", "printing"])
def test_a_kind_that_goes_through_a_connection_is_refused_as_a_persons_own(client: TestClient, db_url: str,
                                                                            kind: str) -> None:
    got = put(client, 0, [{"kind": "reminders", "value": "offer"}, {"kind": kind, "value": "offer"}])
    assert got.status_code == 422, got.text
    assert TrustRefused.model_validate(got.json()).model_dump(exclude={"detail"}) == {"kind": kind, "reason": "not_here"}
    assert stored(db_url) == [] and read(client).revision == 0, "nothing was stored, not even the kind that was fine"


def test_a_kind_that_is_not_one_is_refused_and_stores_nothing(client: TestClient, db_url: str) -> None:
    got = put(client, 0, [{"kind": "purchases", "value": "act"}])
    assert got.status_code == 422 and got.json()["reason"] == "unknown_kind"
    assert client.put(URL, json={"revision": 0, "picks": [{"kind": "reminders", "value": "maybe"}]},
                      headers=ORIGIN).status_code == 422
    assert stored(db_url) == []


def test_a_write_from_another_site_or_with_no_session_is_refused(client: TestClient, db_url: str) -> None:
    assert put(client, 0, [{"kind": "reminders", "value": "offer"}],
               headers={"origin": "https://elsewhere.test"}).status_code == 403
    client.cookies.clear()
    assert put(client, 0, [{"kind": "reminders", "value": "offer"}]).status_code == 401
    assert client.get(URL).status_code == 401
    assert stored(db_url) == []


def test_a_person_reads_and_writes_only_their_own_rows(client: TestClient, home: Home, db_url: str) -> None:
    assert put(client, 0, [{"kind": "reminders", "value": "offer"}]).status_code == 200
    as_(client, home.sam_token)
    assert values(read(client))["reminders"] == ("act", None) and read(client).revision == 0
    assert put(client, 0, [{"kind": "reminders", "value": "offer"}]).status_code == 200
    assert stored(db_url) == [(home.household, home.alana, "reminders", "offer"),
                              (home.household, home.sam, "reminders", "offer")]
    as_(client, home.alana_token)
    assert read(client).revision == 1


def test_another_households_rows_are_neither_shown_nor_touched(client: TestClient, home: Home, db_url: str) -> None:
    with psycopg.connect(db_url, autocommit=True) as conn:
        other = admin.add_household(conn, "next door", "UTC")
        them = admin.add_person(conn, other, "Kai")
        conn.execute("INSERT INTO trust_revisions (household_id, person_id, version) VALUES (%s, %s, 3)", (other, them))
        conn.execute("INSERT INTO trust_settings (household_id, person_id, kind, value) "
                     "VALUES (%s, %s, 'reminders', 'offer')", (other, them))
    body = read(client)
    assert body.revision == 0 and values(body)["reminders"] == ("act", None)
    assert put(client, 0, []).status_code == 200
    assert stored(db_url) == [(other, them, "reminders", "offer")]


def test_the_store_out_of_reach_reads_as_unavailable() -> None:
    async def go() -> None:
        with pytest.raises(TrustUnavailable):
            await PostgresTrust(down_database(unreachable_conninfo())).stored(Scope.of_person(1, 1))

    asyncio.run(asyncio.wait_for(go(), 10))
