"""`GET`/`PUT /api/connections/{id}/trust` through the real app (`ashley.api.trust`): a connection's approvals, the kinds
its service serves with the value in force and why a row is locked; any member adds an approval to a household connection
but only an admin or the person who added it takes one off; a person's own connection is that person's alone; and a mailbox
handed to the household keeps its approvals, and the person who shared it keeps control of them."""

import psycopg
import pytest
from ashley.api.trust_models import TrustSettings
from ashley.mail.mailbox import Mailbox
from ashley.people import admin
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, scalar
from fastapi.testclient import TestClient
from oauth_google_support import FakeGoogle
from oauth_home_support import ORIGIN, Home, as_, client as client, connect, google as google, home as home

from ashley import services


def url(connection: int) -> str:
    return f"/api/connections/{connection}/trust"


def put(client: TestClient, connection: int, revision: int, picks: dict[str, str]):
    body = {"revision": revision, "picks": [{"kind": k, "value": v} for k, v in picks.items()]}
    return client.put(url(connection), json=body, headers=ORIGIN)


def read(client: TestClient, connection: int) -> TrustSettings:
    got = client.get(url(connection))
    assert got.status_code == 200, got.text
    return TrustSettings.model_validate(got.json())


def values(body: TrustSettings) -> dict[str, str]:
    return {r.kind: r.value for r in body.rows}


def kept(db: str, connection: int) -> dict[str, str]:
    with psycopg.connect(db) as conn:
        return dict(conn.execute("SELECT kind, value FROM trust_settings WHERE connection_id = %s", (connection,)).fetchall())


def only_admin(db: str, person: int | None) -> None:
    with psycopg.connect(db, autocommit=True) as conn:
        conn.execute("UPDATE people SET admin = (id = %s)", (person,))


def third(db: str, home: Home) -> int:
    """A person of the household who is neither of the two the tests sign in as."""
    with psycopg.connect(db, autocommit=True) as conn:
        return admin.add_person(conn, home.household, "Kit")


def house(db: str, home: Home, added_by: int) -> int:
    """The household's Home Assistant, added by `added_by`."""
    return int(scalar(db, "INSERT INTO connections (household_id, kind, label, base_url, secret, added_by) "
                      "VALUES (%s, 'home_assistant', 'house', 'http://ha.test', 'x', %s) RETURNING id",
                      (home.household, added_by)))


def mailbox(client: TestClient, google: FakeGoogle) -> int:
    services.register(Mailbox, Mailbox.null())
    assert connect(client, google, "main").endswith("connected")
    [found] = [c for c in client.get("/api/connections").json()["connections"] if c["kind"] == "google"]
    return int(found["id"])


def test_a_connection_lists_the_kinds_its_service_serves_with_the_locked_ones_marked(client: TestClient, home: Home,
                                                                                    db_url: str) -> None:
    ha = house(db_url, home, home.alana)
    body = read(client, ha)
    assert body.connection_id == ha and body.revision == 0
    assert {r.kind: (r.value, r.locked) for r in body.rows} == {
        "house_removals": ("offer", "irreversible"), "house_setup": ("act", None), "lists": ("act", None)}
    assert not next(r for r in body.rows if r.kind == "house_removals").can_loosen
    assert put(client, ha, 0, {"money": "offer"}).status_code == 422, "money is a ledger's, not the house's"
    refused = put(client, ha, 0, {"house_removals": "act"})
    assert refused.status_code == 422 and refused.json()["reason"] == "locked"
    assert kept(db_url, ha) == {}


def test_any_member_adds_an_approval_to_a_household_connection(client: TestClient, home: Home, db_url: str) -> None:
    kit = third(db_url, home)
    only_admin(db_url, kit)
    ha = house(db_url, home, home.alana)
    as_(client, home.sam_token)
    assert not any(r.can_loosen for r in read(client, ha).rows), "a member who is not the adder cannot remove any"
    added = put(client, ha, 0, {"house_setup": "offer"})
    assert added.status_code == 200, added.text
    assert kept(db_url, ha) == {"house_setup": "offer"}
    assert values(read(client, ha))["house_setup"] == "offer"
    as_(client, home.alana_token)
    assert values(read(client, ha))["house_setup"] == "offer", "it is the connection's, so every member sees it"
    assert kept(db_url, ha) and read(client, ha).revision == 1


def test_a_member_cannot_remove_a_household_approval_but_can_keep_it_and_add_another(client: TestClient, home: Home,
                                                                                     db_url: str) -> None:
    only_admin(db_url, third(db_url, home))
    ha = house(db_url, home, home.alana)
    as_(client, home.alana_token)
    assert put(client, ha, 0, {"house_setup": "offer"}).status_code == 200
    as_(client, home.sam_token)
    refused = put(client, ha, 1, {})
    assert refused.status_code == 403 and refused.json()["code"] == "not_yours"
    assert kept(db_url, ha) == {"house_setup": "offer"} and read(client, ha).revision == 1
    assert put(client, ha, 1, {"house_setup": "offer", "lists": "offer"}).status_code == 200, "control: adding is allowed"
    assert kept(db_url, ha) == {"house_setup": "offer", "lists": "offer"}


def test_the_person_who_added_a_household_connection_removes_its_approvals(client: TestClient, home: Home,
                                                                          db_url: str) -> None:
    only_admin(db_url, third(db_url, home))
    ha = house(db_url, home, home.alana)
    as_(client, home.sam_token)
    assert put(client, ha, 0, {"house_setup": "offer"}).status_code == 200
    as_(client, home.alana_token)
    assert read(client, ha).rows[1].can_loosen
    assert put(client, ha, 1, {}).status_code == 200
    assert kept(db_url, ha) == {}


def test_an_admin_removes_a_household_approval_they_did_not_add(client: TestClient, home: Home, db_url: str) -> None:
    kit = third(db_url, home)
    only_admin(db_url, home.sam)
    ha = house(db_url, home, kit)
    as_(client, home.alana_token)
    assert put(client, ha, 0, {"lists": "offer"}).status_code == 200
    assert put(client, ha, 1, {}).status_code == 403, "control: neither the adder nor an admin"
    only_admin(db_url, home.sam)
    as_(client, home.sam_token)
    assert put(client, ha, 1, {}).status_code == 200
    assert kept(db_url, ha) == {}


def test_a_stale_revision_is_409_and_a_connection_the_person_cannot_see_is_404(client: TestClient, home: Home,
                                                                              google: FakeGoogle, db_url: str) -> None:
    ha = house(db_url, home, home.alana)
    assert put(client, ha, 0, {"lists": "offer"}).status_code == 200
    stale = put(client, ha, 0, {"house_setup": "offer"})
    assert stale.status_code == 409 and stale.json()["code"] == "version_conflict"
    assert kept(db_url, ha) == {"lists": "offer"}
    box = mailbox(client, google)
    as_(client, home.sam_token)
    assert client.get(url(box)).status_code == 404 and put(client, box, 0, {"messages": "offer"}).status_code == 404
    assert client.get(url(99999)).status_code == 404


def test_a_mailbox_handed_to_the_household_keeps_its_approvals_and_its_sharer_keeps_control(
        client: TestClient, home: Home, google: FakeGoogle, db_url: str) -> None:
    only_admin(db_url, third(db_url, home))
    box = mailbox(client, google)
    assert values(read(client, box)) == {"messages": "offer"}, "sending asks first until she says otherwise"
    assert put(client, box, 0, {"messages": "act"}).status_code == 200
    assert client.patch(f"/api/connections/{box}", json={"holder": "household"}, headers=ORIGIN).status_code == 200
    assert kept(db_url, box) == {"messages": "act"}, "its approvals moved with it"
    as_(client, home.sam_token)
    assert values(read(client, box)) == {"messages": "act"}
    assert put(client, box, 1, {"messages": "offer"}).status_code == 200, "a member makes her more careful"
    assert put(client, box, 2, {"messages": "act"}).status_code == 403, "control: a member cannot loosen it again"
    as_(client, home.alana_token)
    assert put(client, box, 2, {"messages": "act"}).status_code == 200, "the person who shared it can"
    assert kept(db_url, box) == {"messages": "act"}


@pytest.mark.parametrize("bad", [{"purchases": "offer"}])
def test_a_kind_that_is_not_one_is_refused(client: TestClient, home: Home, db_url: str, bad: dict[str, str]) -> None:
    ha = house(db_url, home, home.alana)
    got = put(client, ha, 0, bad)
    assert got.status_code == 422 and got.json()["reason"] == "unknown_kind" and kept(db_url, ha) == {}
