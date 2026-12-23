"""The household's read of what she did on her own: a row is `shared` only when the turn was said where the household
hears it and the call went through a connection the household holds whose kind says `shared`; the read gives shared rows
alone, newest first and bounded, with no person, reason or argument. Over a real database and the real connections."""

import os
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime, timedelta

import psycopg
from alembic import command
from ashley import services
from ashley.channels import standing
from ashley.channels.model import Audience, Inbound
from ashley.connections.connections import Connections
from ashley.connections.kinds import ConnectionKinds
from ashley.connections.model import Holder
from ashley.connections.postgres import PostgresConnections
from ashley.connections.sealing import Sealer
from ashley.db.migrate import alembic_config
from ashley.db.pool import PoolDatabase
from ashley.hearing import MAY_HEAR
from ashley.home_assistant.kind import HOME_ASSISTANT
from ashley.inference.model import ToolCall
from ashley.senses.outside_record import DoneAction, HouseholdAction, OutsideRecord
from ashley.senses.postgres_outside_record import PostgresOutsideRecord
from ashley.tools import house_state_config
from ashley.tools.house_tools import HouseTools
from ashley.tools.outside import Outside, Standing
from ashley.tools.tools import Tools
from ashley.undo import Undo
from contract.conversations_support import db_url as db_url, household, migrated_template as migrated_template
from contract.conversations_support import person, run, scalar
from outside_ask_support import CONVERSATION, TURN, Fake, asked, spec
from test_house_tools import LOOK, RULES, house
from test_proposals_migration import revision_named

LAMP = "Changed something in the house"


@dataclass
class Through(Fake):
    """A source whose calls go through the connection `via`."""

    via: int | None = None

    async def connection(self, call: ToolCall) -> int | None:
        return self.via


@dataclass
class Home:
    url: str
    home: int
    alana: int
    connections: PostgresConnections
    record: PostgresOutsideRecord

    async def connect(self, kind: str, holder: Holder = "household") -> int:
        made = await self.connections.add(self.home, kind, "", "https://thing.example", "s", self.alana, holder)
        return made.id

    def standing(self, audience: Audience = "present") -> Standing:
        """What the channel layer says of a turn nobody asked for, said to `audience`."""
        found = standing.of(Inbound(household_id=self.home, thread="device:3", text="x", kind="chat", medium="text",
                                    audience=audience, speaker_id=self.alana, shared=False, place=None,
                                    channel="device", unprompted=True, author="household"))
        assert found is not None
        return found

    async def did(self, source: Tools, call: ToolCall, audience: Audience = "present") -> None:
        outside = Outside(source, self.standing(audience), (CONVERSATION, TURN), unasked=True)
        await outside.catalogue()
        got = await outside.call(call)
        assert not got.is_error, got.content

    async def lamp(self, via: int | None, audience: Audience = "present", label: str = LAMP) -> None:
        source = Through((replace(spec("lamp", tier="runs"), label=label),), via=via)
        await self.did(source, asked("lamp", "a"), audience)

    async def shared(self, limit: int = 20) -> tuple[HouseholdAction, ...]:
        return await self.record.of_household(self.home, limit)

    def written(self) -> list[tuple[int | None, str]]:
        with psycopg.connect(self.url) as conn:
            return [(r[0], r[1]) for r in conn.execute(
                "SELECT connection_id, visibility FROM outside_actions ORDER BY id").fetchall()]


@asynccontextmanager
async def wired(url: str) -> AsyncGenerator[Home]:
    home = household(url)
    database = PoolDatabase(url, connect_timeout_s=5.0)
    await database.open()
    connections = PostgresConnections(database, Sealer({1: os.urandom(32)}, current=1))
    record = PostgresOutsideRecord(database, 90 * 86400.0, 7 * 86400.0, 7 * 86400.0)
    services.register(ConnectionKinds, ConnectionKinds((
        *services.get(ConnectionKinds).all(),
        replace(HOME_ASSISTANT, name="own_house", holders=frozenset({"person"})))))
    services.register(Connections, connections)
    services.unregister(OutsideRecord)
    services.register(OutsideRecord, record)
    try:
        yield Home(url, home, person(url, home, "Alana"), connections, record)
    finally:
        await database.close()


def scenario(url: str, body: Callable[[Home], Awaitable[None]]) -> None:
    async def go() -> None:
        async with wired(url) as h:
            await body(h)

    run(go())


def test_a_house_action_said_to_the_household_is_read_by_it_with_no_person_reason_or_argument(db_url: str) -> None:
    async def body(h: Home) -> None:
        via = await h.connect("home_assistant")
        await h.lamp(via)
        await h.lamp(via, "household")
        assert h.written() == [(via, "shared")] * 2
        got = await h.shared()
        assert [(a.label, a.summary, a.undone) for a in got] == [(LAMP, LAMP, None)] * 2
        assert set(asdict(got[0])) == {"id", "label", "summary", "at", "undone"}

    scenario(db_url, body)


def test_a_private_turns_house_action_is_not_read(db_url: str) -> None:
    async def body(h: Home) -> None:
        via = await h.connect("home_assistant")
        await h.lamp(via, "owner")
        assert h.written() == [(via, "private")] and await h.shared() == ()

    scenario(db_url, body)


def test_money_mail_and_a_persons_own_connection_are_not_read(db_url: str) -> None:
    async def body(h: Home) -> None:
        money = await h.connect("sure")
        mail = await h.connect("google")
        own_mail = await h.connect("google", "person")
        own_house = await h.connect("own_house", "person")
        for via in (money, mail, own_mail, own_house):
            await h.lamp(via)
        assert [v for v, _ in h.written()] == [money, mail, own_mail, own_house]
        assert await h.shared() == ()

    scenario(db_url, body)


def test_a_call_through_no_connection_a_gone_one_or_an_unknown_kind_is_not_read(db_url: str) -> None:
    async def body(h: Home) -> None:
        via = await h.connect("home_assistant")
        with psycopg.connect(h.url) as conn:
            conn.execute("UPDATE connections SET kind = 'from_a_later_release' WHERE id = %s", (via,))
        for named in (via, via + 1000, None):
            await h.lamp(named)
        assert [v for _, v in h.written()] == ["private"] * 3 and await h.shared() == ()

    scenario(db_url, body)


def test_house_do_goes_through_the_households_house(db_url: str) -> None:
    async def body(h: Home) -> None:
        via = await h.connect("home_assistant")
        source = HouseTools(house(), RULES, LOOK, house_state_config.load(), "", h.home)
        call = ToolCall("c", "house_do", {"action": "light.turn_on", "name": "Porch String"})
        await h.did(source, call)
        assert h.written() == [(via, "shared")]
        assert [(a.label, a.summary) for a in await h.shared()] == [(LAMP, "Porch String on")]
        await h.did(source, call, "owner")
        with psycopg.connect(h.url) as conn:
            kept = conn.execute("SELECT summary FROM outside_actions WHERE visibility = 'private'").fetchall()
        assert kept == [(f"{LAMP} (action: light.turn_on)",)]

    scenario(db_url, body)


def test_a_removed_persons_and_a_removed_connections_shared_rows_stay(db_url: str) -> None:
    async def body(h: Home) -> None:
        via = await h.connect("home_assistant")
        await h.lamp(via)
        with psycopg.connect(h.url) as conn:
            conn.execute("UPDATE people SET removed_at = now() WHERE id = %s", (h.alana,))
        assert await h.connections.remove(via, h.home, None)
        assert [a.label for a in await h.shared()] == [LAMP]

    scenario(db_url, body)


def test_the_read_is_this_households_newest_first_bounded_without_evals_and_says_how_an_undo_stands(db_url: str) -> None:
    other = household(db_url, "other")
    for number, is_eval in ((40, False), (41, True)):
        with psycopg.connect(db_url) as conn:
            conn.execute("INSERT INTO conversations (id, household_id, kind, eval) OVERRIDING SYSTEM VALUE "
                         "VALUES (%s, %s, 'chat', %s)", (number, other, is_eval))

    async def body(h: Home) -> None:
        def row(label: str, minutes: int, home: int = h.home, conversation: int = 40) -> DoneAction:
            return DoneAction(home, h.alana, conversation, TURN, "lamp", label, "runs", None, None,
                              datetime.now(UTC) - timedelta(minutes=minutes), label, undo=Undo("todo_remove", "1"),
                              connection_id=1, visibility="shared")

        for action in (row("old", 30), row("new", 1), row("middle", 10), row("theirs", 0, other),
                       row("evaluated", 0, conversation=41)):
            await h.record.done(action)
        newest = (await h.shared())[0]
        assert await h.record.claim_undo(h.home, h.alana, newest.id, 60)
        await h.record.settle_undo(newest.id, "undone")
        assert [(a.label, a.undone) for a in await h.shared()] == [("new", "undone"), ("middle", None), ("old", None)]
        assert [a.label for a in await h.shared(2)] == ["new", "middle"]

    scenario(db_url, body)


def test_shared_alone_is_what_a_hearer_nobody_knows_may_hear(db_url: str) -> None:
    with psycopg.connect(db_url) as conn:
        heard = conn.execute(
            ("SELECT visibility FROM (SELECT v AS visibility, 1::bigint AS owner_id FROM unnest("
             "ARRAY['shared', 'discreet', 'members', 'private']) v) r WHERE " + MAY_HEAR).encode(),
            {"speaker": None, "owner_only": False}).fetchall()
    assert heard == [("shared",)]


def test_a_row_from_before_the_migration_and_one_an_older_pod_inserts_after_it_are_private(empty_database: str) -> None:
    this, before = revision_named("outside_visibility")
    command.upgrade(alembic_config(empty_database), before)
    home = household(empty_database)
    insert = ("INSERT INTO outside_actions (household_id, person_id, conversation_id, turn_id, tool, summary, tier, "
              "decision, label) VALUES (%s, 1, 40, 100, 'lamp', 'x', 'runs', 'run', %s) RETURNING id")
    scalar(empty_database, insert, (home, "kept before"))
    command.upgrade(alembic_config(empty_database), this)
    scalar(empty_database, insert, (home, "from an older pod"))
    command.upgrade(alembic_config(empty_database), "head")

    async def go() -> None:
        database = PoolDatabase(empty_database, connect_timeout_s=5.0)
        await database.open()
        try:
            record = PostgresOutsideRecord(database, 90 * 86400.0, 7 * 86400.0, 7 * 86400.0)
            assert await record.of_household(home, 20) == ()
            assert [(a.visibility, a.connection_id) for a in await record.of_turn(40, 100)] == [("private", None)] * 2
        finally:
            await database.close()

    run(go())
    command.downgrade(alembic_config(empty_database), before)
    assert scalar(empty_database, "SELECT count(*) FROM outside_actions") == 2
