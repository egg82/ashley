"""A person with `people.removed_at` set, over a real database: outside the household for everyone who asks who is of it
(People, sign-in, admin, voice), and still named by what they left. Nothing in the app sets it yet, so each test does."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import timedelta

import pytest
from admin_role_support import Deployment, admins, deployment, session_for, set_admin
from ashley import services
from ashley.channels.speaker import who
from ashley.channels.voice.heard_as import MatchPolicy, match
from ashley.channels.voice.postgres_voices import PostgresVoices
from ashley.db.pool import PoolDatabase
from ashley.inference.voiceprint import Voiceprint
from ashley.people.model import HouseholdEdit
from ashley.people.people import People
from ashley.people.postgres import PostgresPeople
from ashley.people.postgres_admins import PostgresAdmins
from ashley.people.postgres_household_write import PostgresHouseholdWriter
from ashley.senses.presence import Presence
from ashley.signin import policy as signin_policy
from ashley.signin.postgres import PostgresSessions
from contract.conversations_support import db_now, db_url as db_url, migrated_template as migrated_template, scalar
from respond_support import FakePresence, inbound
from voice_support import LOGS_ONLY, satellite_row

DECIDES: MatchPolicy = replace(LOGS_ONLY, decides=True)


def over[T](url: str, body: Callable[[PoolDatabase], Awaitable[T]]) -> T:
    async def scenario() -> T:
        database = PoolDatabase(url)
        await database.open()
        try:
            return await body(database)
        finally:
            await database.close()
    return asyncio.run(scenario())


def remove(url: str, person: int) -> None:
    scalar(url, "UPDATE people SET removed_at = now() WHERE id = %s RETURNING id", (person,))


@pytest.fixture
def home(db_url: str) -> Deployment:
    return deployment(db_url)


def test_a_removed_person_is_in_past_and_no_longer_in_people(home: Deployment) -> None:
    set_admin(home.url, home.ben)
    remove(home.url, home.ben)
    found = over(home.url, lambda db: PostgresPeople(db).household(home.first))
    assert found is not None
    assert [p.id for p in found.people] == [home.ana, home.cy]
    assert [(p.id, p.name, p.admin) for p in found.past] == [(home.ben, "Ben", False)]
    assert [p.id for p in found.ever] == [home.ana, home.cy, home.ben]


def test_a_household_edit_answers_the_same_people_a_read_does(home: Deployment) -> None:
    remove(home.url, home.ben)
    edit = HouseholdEdit("home", "UTC", "", "en-US", "metric", "24h", None, None)
    found = over(home.url, lambda db: PostgresHouseholdWriter(db).put(home.first, home.ana, edit))
    assert found is not None
    assert ([p.id for p in found.people], [p.id for p in found.past]) == ([home.ana, home.cy], [home.ben])


def test_a_removed_person_s_account_is_nobody_s(home: Deployment) -> None:
    remove(home.url, home.ben)
    assert over(home.url, lambda db: PostgresPeople(db).person_for("oidc", "sub-ben")) is None
    kept = over(home.url, lambda db: PostgresPeople(db).person_for("oidc", "sub-ana"))
    assert kept is not None and kept.id == home.ana
    accounts = over(home.url, lambda db: PostgresPeople(db).accounts(home.first, "oidc"))
    assert [a.person_id for a in accounts] == [home.ana, home.cy]


def test_a_removed_person_s_session_is_not_found_and_none_opens(home: Deployment) -> None:
    tokens = [session_for(home.url, p) for p in (home.ana, home.ben)]

    async def found(db: PoolDatabase) -> list[bool]:
        sessions = PostgresSessions(db, signin_policy.load())
        return [await sessions.find(t) is not None for t in tokens]
    assert over(home.url, found) == [True, True]
    remove(home.url, home.ben)
    assert over(home.url, found) == [True, False]
    before = scalar(home.url, "SELECT count(*) FROM sessions")
    assert over(home.url, lambda db: PostgresSessions(db, signin_policy.load()).open("oidc", "sub-ben")) is None
    assert scalar(home.url, "SELECT count(*) FROM sessions") == before, "no session row is left behind"


def test_the_first_admin_is_the_earliest_person_not_removed(home: Deployment) -> None:
    remove(home.url, home.ana)
    assert over(home.url, lambda db: PostgresAdmins(db).ensure_one(home.first)) == home.ben


def test_a_removed_admin_does_not_count_as_one(home: Deployment) -> None:
    set_admin(home.url, home.cy)
    remove(home.url, home.cy)
    assert over(home.url, lambda db: PostgresAdmins(db).ensure_one(home.first)) == home.ana


def test_the_last_admin_not_removed_is_never_revoked(home: Deployment) -> None:
    set_admin(home.url, home.ana)
    set_admin(home.url, home.ben)
    remove(home.url, home.ben)
    assert over(home.url, lambda db: PostgresAdmins(db).put(home.first, home.ana, False, home.ana)) == "last_admin"
    assert home.ana in admins(home.url)


@pytest.mark.parametrize("admin", [True, False])
def test_a_removed_person_s_admin_is_not_set(home: Deployment, admin: bool) -> None:
    set_admin(home.url, home.ana)
    set_admin(home.url, home.ben, not admin)
    remove(home.url, home.ben)
    assert over(home.url, lambda db: PostgresAdmins(db).put(home.first, home.ben, admin, home.ana)) == "not_found"
    assert (home.ben in admins(home.url)) is not admin


def test_a_removed_person_s_voice_is_an_unknown_speaker(home: Deployment) -> None:
    device = satellite_row(home.url, home.first).device.id
    until = db_now(home.url) + timedelta(minutes=30)
    said = Voiceprint((1.0, 0.0), "titanet", 5000)

    async def enrol(db: PoolDatabase) -> None:
        await PostgresVoices(db).arm(device, home.ben, 1, until)
        await PostgresVoices(db).enrol(device, said)

    async def speaker(db: PoolDatabase) -> int | None:
        heard = match(said, await PostgresVoices(db).prints(home.first, "titanet"), None, DECIDES).person_id
        services.register(People, PostgresPeople(db))
        services.register(Presence, FakePresence())
        try:
            found = (await who(replace(inbound(), household_id=home.first, heard_as=heard))).speaker
        finally:
            services.unregister(People)
            services.unregister(Presence)
        return None if found is None else found.id
    over(home.url, enrol)
    assert over(home.url, speaker) == home.ben
    remove(home.url, home.ben)
    assert over(home.url, speaker) is None
