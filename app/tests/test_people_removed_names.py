"""What a removed person left still names them, wherever a person id is shown as a name: turns, facts, reminders and who
set a shared setting. Whoever is chosen, spoken to or listed as of the household is never them."""

import asyncio
from collections.abc import Generator
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from ashley import services
from ashley.api.bench_asks import asks_of
from ashley.api.person import person_signed_in
from ashley.channels import steering
from ashley.channels.model import Inbound
from ashley.channels.prompt import messages, said_before
from ashley.channels.wake import reminder as reminders
from ashley.connections.connections import Connections
from ashley.conversations.conversations import Conversations
from ashley.conversations.model import Conversation, Turn
from ashley.main import create_app
from ashley.memory import writer_prompt
from ashley.memory.model import Fact
from ashley.people.model import Household
from ashley.people.people import People
from ashley.senses.wakes import Reminder
from ashley.settings import Settings
from ashley.signin.model import SignedIn
from ashley.inference.model import Message, ToolCall
from ashley.tools.reminders import ReminderTools
from ashley.workshop.model import Owner
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, scalar
from fastapi import FastAPI
from fastapi.testclient import TestClient
from oauth_home_support import ORIGIN, Home, as_, client as client, google as google, home as home
from respond_support import ALANA, HOME, SAM, FakeConversations, FakePeople, inbound

LEFT = replace(HOME, people=(ALANA,), past=(SAM,))
AT = datetime(2026, 10, 27, 19, 42, tzinfo=UTC)
OLD = Turn(1, "person", SAM.id, "feed the cat", AT)
NOW = Turn(2, "person", ALANA.id, "hello", AT)
TALK = Conversation(5, HOME.id, "chat", frozenset({ALANA.id, SAM.id}), AT, AT, "open", (OLD, NOW))


class Left(FakePeople):
    async def household(self, household_id: int) -> Household | None:
        return LEFT if household_id == LEFT.id else None


@pytest.fixture
def left() -> Generator[FastAPI]:
    app = create_app(Settings(database_url="", build_version="t", public_url="https://ashley.test"))
    app.dependency_overrides[person_signed_in] = lambda: SignedIn(1, ALANA)
    services.register(People, Left())
    services.register(Conversations, FakeConversations({TALK.id: TALK}))
    yield app
    services.unregister(People)
    services.unregister(Conversations)


def test_her_prompt_names_who_said_an_old_line() -> None:
    assert "Sam: feed the cat" in messages((OLD,), NOW, LEFT)[0].text
    assert "Sam: feed the cat" in said_before((OLD,), LEFT)[0]


def test_what_was_said_meanwhile_names_who_said_it(left: FastAPI) -> None:
    [(_, said), _] = asyncio.run(steering.hand(inbound(), TALK.id, 0, ()))
    assert said.text == "Sam just said: feed the cat"


def test_the_memory_writer_reads_the_name_but_is_not_told_they_are_of_the_household() -> None:
    known = Fact(3, HOME.id, SAM.id, SAM.id, "shared", "preference", False, "Sam likes tea", 5, AT, None, None)
    [asked] = writer_prompt.prompt(TALK, (known,), LEFT, AT).messages
    assert isinstance(asked, Message)
    text = asked.text
    assert f"about Sam ({SAM.id}), owner Sam ({SAM.id})" in text and f"[turn 1] Sam ({SAM.id}):" in text
    assert text.split("People:\n")[1].split("\n\n")[0] == f"- {ALANA.id}: Alana"


def test_an_earlier_conversation_and_a_bench_s_asks_name_the_speaker(left: FastAPI) -> None:
    got = TestClient(left, base_url="https://ashley.test").get(f"/api/chat/conversations/{TALK.id}")
    assert got.status_code == 200, got.text
    assert [line["speaker"] for line in got.json()["lines"]] == ["Sam", "Alana"]
    assert [a.speaker for a in asyncio.run(asks_of(Owner(HOME.id, ALANA.id), (1,)))] == ["Sam"]


def test_a_reminder_fires_though_its_maker_was_removed_and_never_for_a_removed_person(
        left: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[Inbound] = []

    async def respond(turn: Inbound) -> None:
        asked.append(turn)
    monkeypatch.setattr(reminders, "respond", respond)
    by_sam = Reminder(HOME.id, ALANA.id, SAM.id, "water the ferns", AT, None)
    assert asyncio.run(reminders.fired(7, by_sam)) == ("turn", None)
    assert [t.speaker_id for t in asked] == [ALANA.id] and "Sam asked" in (asked[0].note or "")
    for_sam = replace(by_sam, person_id=SAM.id, made_by=ALANA.id)
    assert asyncio.run(reminders.fired(8, for_sam)) == ("no_person", None)
    assert len(asked) == 1


def _remove(url: str, person: int) -> None:
    scalar(url, "UPDATE people SET removed_at = now() WHERE id = %s RETURNING id", (person,))


def test_the_reminders_page_and_her_list_name_a_removed_maker_whom_she_cannot_choose(
        db_url: str, client: TestClient, home: Home) -> None:
    due = datetime.now(UTC) + timedelta(days=2)
    repeat = '{"freq": "daily", "every": 1, "anchor": "2027-03-07T09:00"}'
    made = int(scalar(db_url, "INSERT INTO wakes (household_id, kind, event_id, event, at, due_at, person_id, made_by, "
                              "brief, repeat) VALUES (%s, 'reminder', 'r1', 'reminder', %s, %s, %s, %s, 'ferns', %s::jsonb) "
                              "RETURNING id", (home.household, due, due, home.alana, home.sam, repeat)))
    _remove(db_url, home.sam)
    [shown] = client.get("/api/reminders").json()["reminders"]
    assert (shown["person"]["name"], shown["made_by"]["name"]) == ("Alana", "Sam")
    changed = client.patch(f"/api/reminders/{made}", json={"method": None}, headers=ORIGIN)
    assert changed.status_code == 200 and changed.json()["made_by"]["name"] == "Sam"
    assert client.portal is not None
    tools = ReminderTools(home.household, home.alana, private=True)
    listed = client.portal.call(tools.call, ToolCall("c1", "reminders", {}))
    assert '"made_by": "Sam"' in listed.content or '"made_by":"Sam"' in listed.content
    chosen = client.portal.call(tools.call, ToolCall("c2", "remind", {"for": "Sam", "at": "2099-01-01", "what": "x"}))
    assert chosen.is_error


def test_a_fact_about_or_from_a_removed_person_is_listed_with_their_name(
        db_url: str, client: TestClient, home: Home) -> None:
    talk = scalar(db_url, "INSERT INTO conversations (household_id, kind) VALUES (%s, 'chat') RETURNING id",
                  (home.household,))
    for about, owner in ((home.sam, home.alana), (home.alana, home.sam)):
        scalar(db_url, "INSERT INTO facts (household_id, about_id, owner_id, visibility, visibility_stated, kind, standing, "
                       "text, source_conversation_id, valid_from) VALUES (%s, %s, %s, 'discreet', false, 'preference', "
                       "false, 'likes tea', %s, now()) RETURNING id", (home.household, about, owner, talk))
    _remove(db_url, home.sam)
    got = client.get("/api/memory/facts")
    assert got.status_code == 200, got.text
    assert {(f["about"]["name"], f["owner"]["name"]) for f in got.json()["items"]} == {("Sam", "Alana"), ("Alana", "Sam")}


def test_who_set_a_shared_setting_word_or_connection_is_still_named(
        db_url: str, client: TestClient, home: Home) -> None:
    async def add() -> int:
        return (await services.get(Connections).add(home.household, "home_assistant", "", "http://ha.test:8123", "token",
                                                    home.sam, None)).id
    assert client.portal is not None
    cid = client.portal.call(add)
    as_(client, home.sam_token)
    assert client.put(f"/api/connections/{cid}/settings", headers=ORIGIN, json={
        "revision": 0, "values": [{"key": "reads", "ids": ["script.a"]}]}).status_code == 200
    assert client.put("/api/lexicon/Mochi", headers=ORIGIN, json={"spoken": "Moh-chee"}).status_code == 200
    _remove(db_url, home.sam)
    assert client.get("/api/me").status_code == 401, "control: Sam is out"
    as_(client, home.alana_token)
    assert client.get(f"/api/connections/{cid}/settings").json()["updated_by"]["name"] == "Sam"
    assert client.get(f"/api/connections/{cid}/settings/history").json()["changes"][0]["edited_by"]["name"] == "Sam"
    assert client.get("/api/lexicon").json()["words"][0]["edited_by"]["name"] == "Sam"
    listed = client.get("/api/connections").json()
    assert [c["added_by"]["name"] for c in listed["connections"] if c["id"] == cid] == ["Sam"]
    assert [p["name"] for p in client.get("/api/people").json()["people"]] == ["Alana"]
