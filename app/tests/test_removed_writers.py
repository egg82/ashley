"""A writer that checks a person exists refuses a removed one, over a real database, and takes them again once
`people.removed_at` alone is cleared; `python -m ashley.people list` marks them."""

from datetime import timedelta

import psycopg
import pytest
from admin_role_support import Deployment
from ashley import services
from ashley.channels.voice.postgres_voices import PostgresVoices
from ashley.channels.voice.voices import UnknownEnrolee
from ashley.connections.kinds import ConnectionKinds
from ashley.connections.postgres import PostgresConnections
from ashley.connections.settings_write_postgres import PostgresSettingsWriter
from ashley.db.pool import PoolDatabase
from ashley.inference.voiceprint import Voiceprint
from ashley.people import admin
from ashley.people.__main__ import execute, parser
from ashley.people.postgres_accounts import PostgresAccounts
from ashley.signin.identity import sub_prefix
from ashley.signin.postgres_unmapped import PostgresUnmapped
from ashley.trust.postgres_trust_write import PostgresTrustWriter
from ashley.trust.scope import Scope
from ashley.trust.trust import TrustUnavailable
from ashley.watches.postgres import PostgresWatches
from ashley.workshop import postgres_screens
from contract.conversations_support import db_now, db_url as db_url, migrated_template as migrated_template, scalar
from test_removed_readers import SEALER, Probe, connection, home as home, removed, seen
from test_watches_postgres import arm_for
from voice_support import satellite_row

pytestmark = pytest.mark.usefixtures("unwired")


def refuses_then_takes(home: Deployment, write: Probe, error: type[Exception]) -> None:
    removed(home.url, home.ben)
    with pytest.raises(error):
        seen(home.url, write)
    removed(home.url, home.ben, False)
    assert seen(home.url, write)


def test_no_watch_is_armed_for_them(home: Deployment) -> None:
    refuses_then_takes(home, lambda db: PostgresWatches(db).arm(arm_for(home.first, home.ben)), ValueError)


@pytest.mark.parametrize("own", [True, False])
def test_no_trust_setting_is_written_for_them_or_their_connection(home: Deployment, own: bool) -> None:
    scope = Scope(home.first, home.ben) if own else Scope(home.first, connection_id=connection(home, "google"))
    refuses_then_takes(home, lambda db: PostgresTrustWriter(db).put(scope, 0, {}, by=home.ana, ports=None, may_loosen=True),
                       TrustUnavailable)


def test_they_add_no_connection(home: Deployment) -> None:
    refuses_then_takes(home, lambda db: PostgresConnections(db, SEALER).add(
        home.first, "google", "", "https://box.test", "secret", home.ben), ValueError)


def test_their_connection_s_settings_are_not_changed(home: Deployment) -> None:
    held, kind = connection(home, "google"), services.get(ConnectionKinds).get("google")
    assert kind is not None

    async def put(db: PoolDatabase) -> object:
        return await PostgresSettingsWriter(db).put(kind, held, home.first, home.ben, 0, {})
    removed(home.url, home.ben)
    assert not seen(home.url, put)
    removed(home.url, home.ben, False)
    assert seen(home.url, put)


def test_no_voice_enrolment_is_armed_for_them(home: Deployment) -> None:
    device, until = satellite_row(home.url, home.first).device.id, db_now(home.url) + timedelta(minutes=30)

    async def arm(db: PoolDatabase) -> bool:
        await PostgresVoices(db).arm(device, home.ben, 1, until)
        return True
    refuses_then_takes(home, arm, UnknownEnrolee)


def test_an_enrolment_armed_before_takes_no_voice(home: Deployment) -> None:
    device, until = satellite_row(home.url, home.first).device.id, db_now(home.url) + timedelta(minutes=30)

    async def arm(db: PoolDatabase) -> bool:
        await PostgresVoices(db).arm(device, home.ben, 1, until)
        return True
    seen(home.url, arm)
    removed(home.url, home.ben)
    assert not seen(home.url, lambda db: PostgresVoices(db).enrol(device, Voiceprint((1.0, 0.0), "titanet", 5000)))
    assert scalar(home.url, "SELECT count(*) FROM voiceprints") == 0
    removed(home.url, home.ben, False)
    assert seen(home.url, lambda db: PostgresVoices(db).enrol(device, Voiceprint((1.0, 0.0), "titanet", 5000)))


def test_a_screen_bench_takes_no_command_of_theirs(home: Deployment) -> None:
    async def of_household(db: PoolDatabase) -> bool:
        async with db.connection() as conn:
            return await postgres_screens.person_is_of(conn, home.first, home.ben)
    assert seen(home.url, of_household)
    removed(home.url, home.ben)
    assert not seen(home.url, of_household)


def test_a_waiting_sign_in_is_not_mapped_to_them(home: Deployment) -> None:
    scalar(home.url, "INSERT INTO signin_unmapped (system, external_id, username) VALUES ('oidc', 'sub-new', 'new') RETURNING 1")

    async def mapped(db: PoolDatabase) -> object:
        return await PostgresUnmapped(db).map_to(sub_prefix("sub-new"), home.first, home.ben, None, home.ana)
    removed(home.url, home.ben)
    assert not seen(home.url, mapped)
    assert scalar(home.url, "SELECT count(*) FROM accounts WHERE external_id = 'sub-new'") == 0
    removed(home.url, home.ben, False)
    assert seen(home.url, mapped)


def test_no_account_is_added_for_them(home: Deployment) -> None:
    async def linked(db: PoolDatabase) -> bool:
        return await PostgresAccounts(db).link(home.ben, "discord", "42", "ben") == "linked"
    removed(home.url, home.ben)
    assert not seen(home.url, linked)
    with psycopg.connect(home.url) as conn, pytest.raises(admin.NotFound):
        admin.add_account(conn, home.ben, "discord", "43")
    removed(home.url, home.ben, False)
    assert seen(home.url, linked)


def test_the_list_marks_a_removed_person(home: Deployment) -> None:
    removed(home.url, home.ben)
    with psycopg.connect(home.url) as conn:
        printed = execute(conn, parser().parse_args(["list", str(home.first)])).splitlines()
    assert printed == [f"{home.ana}\tAna\toidc\tsub-ana", f"{home.ben}\tBen\toidc\tsub-ben\tremoved",
                       f"{home.cy}\tCy\toidc\tsub-cy"]
