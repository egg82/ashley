"""Support for the blind per-connection trust suite (`docs/decisions/outside-words.md`, "What she may just do is a setting
kept per connection, over the floor", and the trust routes of `app/openapi.json`). The real app on a real database; a
house change is a real tool call through `Landing`, the turn's own tools, over an in-memory house.

ASSUMPTIONS (every guess about a name the decision does not give is made here only)
 T1  `Landing(inbound, (conversation, turn), limits)` is the turn's tools: `await landing.call(ToolCall(...))` is one
     tool call of an unprompted turn, as the other suites call it. The app's lifespan registers the real `Tools`.
 T2  An approval is stored by `PUT /api/connections/{id}/trust` with `{revision, picks: [{kind, value}]}`; the kinds
     are `house_setup`, `house_removals`, `reminders`, `lists`, `messages`, `money`, `printing` (the decision's table).
 T3  A call is "held" when the house did not change by it; "just done" when it did. Whether a held call became a
     proposal or was refused (`needs_private`) is not asserted.
 T4  An admin is a person whose `people.admin` and whose session's `admin` are true.
 T5  A household connection's `added_by` is the signed-in person who POSTed it.
"""

import base64
import hashlib
import os
import secrets
from collections.abc import Callable, Coroutine, Generator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, replace
from typing import Any

import httpx2
import psycopg
from ashley import services
from ashley.api.person import SESSION_COOKIE
from ashley.channels.landing import Landing
from ashley.channels.limits import load as load_limits
from ashley.channels.model import Inbound
from ashley.connections.kinds import ConnectionKinds, Pasted
from ashley.connections.model import Listed, Opened
from ashley.google.kind import GMAIL_MODIFY, GOOGLE
from ashley.home_assistant.client import HomeAssistant
from ashley.home_assistant.homes import Home, Homes
from ashley.inference.model import ToolCall
from ashley.main import create_app
from ashley.people import admin
from ashley.senses.outside_record import Cause, OutsideRecord
from ashley.senses.proposal_payloads import Payload, Topic, encode
from ashley.senses.proposals import Proposal, ProposalRefused, Proposals
from ashley.settings import Settings
from ashley.wiring import CONNECTION_KINDS
from fastapi.testclient import TestClient
from house_double_support import MemoryHouse, state
from httpx2 import Response
from mail_gmail_support import FakeGmail, wire
from outside_record_support import MemoryRecord

PUBLIC = "https://ashley.test"
ORIGIN = {"origin": PUBLIC}
APP_KEY = base64.b64encode(os.urandom(32)).decode()
HA_URL, HA_TOKEN = "http://ha.test:8123", "long-lived-token-for-the-test-house"
CONVERSATION, TURN = 40, 100
SETUP, REMOVALS, REMINDERS, MESSAGES = "house_setup", "house_removals", "reminders", "messages"
WRITE: dict[str, Any] = {"op": "write", "kind": "automation", "id": "porch",
                         "data": {"alias": "Porch", "triggers": [], "actions": []}}
"""A house change with a way back (Undo deletes what it made): the kind `house_setup`, which acts unset."""


@dataclass(frozen=True)
class People:
    home: int
    other: int
    alana: int
    sam: int
    ivy: int
    kim: int
    tokens: dict[str, str]


def _session(conn: psycopg.Connection, person: int, household: int, sub: str, admin_now: bool) -> str:
    account = admin.add_account(conn, person, "oidc", sub)
    token = secrets.token_urlsafe(16)
    conn.execute("INSERT INTO sessions (token_sha256, account_id, household_id, expires_at, admin) "
                 "VALUES (%s, %s, %s, now() + interval '1 day', %s)",
                 (hashlib.sha256(token.encode()).digest(), account, household, admin_now))
    return token


def people_in(db_url: str) -> People:
    """Home: Alana and Sam are members, Ivy an admin. Other household: Kim."""
    with psycopg.connect(db_url) as conn:
        home, other = admin.add_household(conn, "home", "America/Denver"), admin.add_household(conn, "other", "UTC")
        alana, sam, ivy = (admin.add_person(conn, home, n) for n in ("Alana", "Sam", "Ivy"))
        kim = admin.add_person(conn, other, "Kim")
        conn.execute("UPDATE people SET admin = true WHERE id = %s", (ivy,))
        return People(home, other, alana, sam, ivy, kim, {
            "alana": _session(conn, alana, home, "a", False), "sam": _session(conn, sam, home, "s", False),
            "ivy": _session(conn, ivy, home, "i", True), "kim": _session(conn, kim, other, "k", False)})


class MemoryProposals(Proposals):
    """Proposals in a dict, for a held change to land in."""

    def __init__(self) -> None:
        self.rows: dict[tuple[int, str, int | None], Proposal[Any]] = {}

    async def propose[P: Payload](self, proposal: Proposal[P], ttl_s: float) -> int:
        name, _ = encode(proposal.payload)
        self.rows[(proposal.made_by, name, None if name == "outside" else proposal.conversation_id)] = proposal
        return len(self.rows)

    async def pending[P: Payload](self, made_by: int, conversation_id: int, topic: Topic[P]) -> Proposal[P] | None:
        return self.rows.get((made_by, topic.name, None if topic.scope == "person" else conversation_id))

    async def take[P: Payload](self, made_by: int, conversation_id: int, topic: Topic[P], turn_id: int,
                               ttl_s: float, *, declined: bool = False) -> Proposal[P]:
        raise ProposalRefused("none")

    async def of(self, made_by: int) -> tuple[Proposal[Payload], ...]:
        return tuple(self.rows.values())

    async def resurface(self, proposal: Proposal[Payload], conversation_id: int, turn_id: int) -> bool:
        raise AssertionError("not used")

    async def retire(self, proposal: Proposal[Payload]) -> bool:
        raise AssertionError("not used")

    async def find[P: Payload](self, proposal_id: int, topic: Topic[P]) -> Proposal[P] | None:
        return None

    async def take_by_id[P: Payload](self, proposal_id: int, topic: Topic[P], made_by: int, turn_id: int,
                                     ttl_s: float, *, declined: bool = False) -> Proposal[P]:
        raise ProposalRefused("none")


class FixedHomes(Homes):
    """Each household in `houses` has the one house given for it; `check` accepts any address."""

    def __init__(self, houses: Mapping[int, MemoryHouse]) -> None:
        self.houses = dict(houses)

    async def of(self, household_id: int) -> Home | None:
        house = self.houses.get(household_id)
        if house is None:
            return None
        http = httpx2.AsyncClient(transport=httpx2.MockTransport(lambda r: httpx2.Response(200, json={})), base_url=HA_URL)
        return Home(household_id, HomeAssistant(http), house)

    async def check(self, base_url: str, token: str) -> None:
        return None


def the_house() -> MemoryHouse:
    house = MemoryHouse(things=[state("switch.lamp", "Lamp", "off", device_class="switch")])
    house.configs_of = {"automation": {"arrive": {"alias": "Arrival"}}, "helper": {}, "script": {}}
    return house


@dataclass
class World:
    client: TestClient
    people: People
    house: MemoryHouse
    gmail: FakeGmail
    db_url: str


async def _ok(base_url: str, secret: str, person_id: int) -> None:
    return None


async def _box(opened: Opened) -> tuple[Listed, ...]:
    return (Listed(f"{opened.secret}@x.test", "mailbox", opened.secret),)


def mail_kind() -> Any:
    """The Google kind, connected by a pasted token and naming one mailbox after it: T6."""
    return replace(GOOGLE, check=_ok, resources=_box, connect=Pasted(), fixed_address=None,
                   schemes=frozenset({"https"}), most=3)


@contextmanager
def world_of(db_url: str, people: People) -> Generator[World]:
    """The app over `db_url`, signed in as Alana, with Alana's household house and a fake Gmail in memory."""
    house, gmail = the_house(), FakeGmail([])
    app = create_app(Settings(database_url=db_url, build_version="t", public_url=PUBLIC, connections_key=APP_KEY))
    with TestClient(app, base_url=PUBLIC, follow_redirects=False) as client:
        services.register(Homes, FixedHomes({people.home: house, people.other: the_house()}))
        services.register(OutsideRecord, MemoryRecord())
        services.register(Proposals, MemoryProposals())
        wire(gmail)
        services.register(ConnectionKinds, ConnectionKinds((*(k for k in CONNECTION_KINDS if k.name != "google"), mail_kind())))
        as_(client, people, "alana")
        yield World(client, people, house, gmail, db_url)


def as_(client: TestClient, people: People, who: str) -> None:
    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE, people.tokens[who], domain="ashley.test")


def connect_ha(client: TestClient) -> int:
    """A Home Assistant connection for the signed-in household, added by the signed-in person; its id."""
    got = client.post("/api/connections", json={"kind": "home_assistant", "label": "", "base_url": HA_URL,
                                                "token": HA_TOKEN}, headers=ORIGIN)
    assert got.status_code == 201, got.text
    return int(got.json()["id"])


def add_mailbox(w: World, who: str, token: str) -> int:
    """A mailbox held by `who` (named `token`@x.test), kept to them; the signed-in person is `who` afterwards."""
    as_(w.client, w.people, who)
    got = w.client.post("/api/connections", json={"kind": "google", "label": token, "base_url": "https://www.googleapis.com",
                                                  "token": token}, headers=ORIGIN)
    assert got.status_code == 201, got.text
    cid = int(got.json()["id"])
    with psycopg.connect(w.db_url, autocommit=True) as conn:
        conn.execute("UPDATE connections SET scopes = %s WHERE id = %s", (["openid", "email", GMAIL_MODIFY], cid))
    w.client.get("/api/connections")
    w.client.get("/api/connections")
    return cid


def hand_over(client: TestClient, connection_id: int) -> Response:
    return client.patch(f"/api/connections/{connection_id}", json={"holder": "household"}, headers=ORIGIN)


# --- the routes -----------------------------------------------------------------------------------------------------


def trust_url(connection_id: int | None) -> str:
    return "/api/trust" if connection_id is None else f"/api/connections/{connection_id}/trust"


def read(client: TestClient, connection_id: int | None = None) -> Response:
    return client.get(trust_url(connection_id))


def value_of(client: TestClient, kind: str, connection_id: int | None = None) -> str:
    got = read(client, connection_id)
    assert got.status_code == 200, got.text
    rows = {r["kind"]: r["value"] for r in got.json()["rows"]}
    return rows[kind]


def put(client: TestClient, picks: Mapping[str, str], connection_id: int | None = None,
        revision: int | None = None) -> Response:
    """Replace the scope's whole choice with `picks`, at `revision` or the one read now."""
    at = revision if revision is not None else int(read(client, connection_id).json()["revision"])
    body = {"revision": at, "picks": [{"kind": k, "value": v} for k, v in picks.items()]}
    return client.put(trust_url(connection_id), json=body, headers=ORIGIN)


def set_value(client: TestClient, kind: str, value: str, connection_id: int | None = None) -> None:
    got = put(client, {kind: value}, connection_id)
    assert got.status_code == 200, got.text


# --- a turn ---------------------------------------------------------------------------------------------------------


def unasked(home: int, person: int | None, thread: str = "push:wake") -> Inbound:
    """A turn no person's message started (a wake): for `person`, or for no one in particular when None."""
    return Inbound(household_id=home, thread=thread, text="arrived", kind="chat", medium="text",
                   audience="owner" if person is not None else "household", speaker_id=person,
                   shared=person is None, place=None, channel="device", remembers=False, later=True, later_by="outbox",
                   source="wake:1", unprompted=True, author="household", cause=Cause("wake", 1))


def asked(home: int, person: int) -> Inbound:
    """A person's own message in their web chat."""
    return Inbound(household_id=home, thread=f"person:{person}:web", text="do it", kind="chat", medium="text",
                   audience="owner", speaker_id=person, shared=False, place=None, channel="web")


def on_app_loop[T](client: TestClient, work: Callable[[], Coroutine[Any, Any, T]]) -> T:
    """Run `work` on the app's own event loop, where its database pool lives."""
    assert client.portal is not None
    return client.portal.call(work)


def call(client: TestClient, inbound: Inbound, name: str, arguments: Mapping[str, Any]) -> str:
    """One tool call in a fresh turn of `inbound`: the reply text."""

    async def go() -> str:
        landing = Landing(inbound, (CONVERSATION, TURN), load_limits())
        await landing.catalogue()
        return (await landing.call(ToolCall("c1", name, dict(arguments)))).content

    return on_app_loop(client, go)


SEND: dict[str, Any] = {"to": ["pat@school.test"], "subject": "Form", "body": "It is signed."}
REMIND: dict[str, Any] = {"for": "Alana", "at": "2030-01-01T09:00", "what": "water the plants"}


def sent(w: World, inbound: Inbound) -> bool:
    """Whether `mail_send` in a turn of `inbound` posted to Gmail."""
    before = len(w.gmail.posted)
    call(w.client, inbound, "mail_send", SEND)
    return len(w.gmail.posted) > before


def changed(w: World, inbound: Inbound) -> bool:
    """Whether `house_change` in a turn of `inbound` wrote the automation to the house."""
    w.house.done.clear()
    call(w.client, inbound, "house_change", WRITE)
    return bool(w.house.done)


def reminded(w: World, inbound: Inbound) -> bool:
    """Whether `remind` in a turn of `inbound` made a reminder."""

    def count() -> int:
        with psycopg.connect(w.db_url) as conn:
            row = conn.execute("SELECT count(*) FROM wakes").fetchone()
        assert row is not None
        return int(row[0])

    before = count()
    call(w.client, inbound, "remind", REMIND)
    return count() > before
