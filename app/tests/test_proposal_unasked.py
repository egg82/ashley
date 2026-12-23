"""Whether nobody asked for what a proposal of hers would do (`Proposal.unasked`): the argument she fills where she
makes it, unknown when she gives none, set by code in her reaction to what a person did at a bench, and kept through the
second raising."""

from datetime import UTC, datetime, timedelta

import pytest

from ashley import services
from ashley.channels import turn_tools
from ashley.channels.wake import bench_react_turn
from ashley.db.pool import PoolDatabase
from ashley.senses.postgres_proposals import PostgresProposals
from ashley.senses.proposal_payloads import REMINDERS, ReminderSchedule
from ashley.senses.proposals import Proposal, Proposals
from ashley.senses.wakes import Reminder
from ashley.tools.reminders import ReminderTools
from ashley.tools.tools import Tools
from ashley.workshop.reactions import Unseen
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import household, person, run, scalar
from contract.memory_support import conversation
from test_house_change import world as house_world
from test_reminder_tools import soon, world as reminder_world
from test_watch_tools import call, world as watch_world
from wake_support import Switchboard

GIVEN: list[tuple[dict[str, object], bool | None]] = [({"unasked": True}, True), ({"unasked": False}, False), ({}, None)]


def kept(url: str) -> bool | None:
    found: bool | None = scalar(url, "SELECT unasked FROM proposals ORDER BY id DESC LIMIT 1")
    return found


@pytest.mark.parametrize(("given", "stored"), GIVEN)
def test_each_tool_that_proposes_keeps_what_she_said_and_none_is_unknown(
        db_url: str, given: dict[str, object], stored: bool | None) -> None:
    async def reminders() -> None:
        async with reminder_world(db_url) as w:
            db = PoolDatabase(db_url, connect_timeout_s=5.0)
            await db.open()
            services.register(Proposals, PostgresProposals(db))
            try:
                board = Switchboard()
                tools = ReminderTools(w.home, w.alana, private=True,
                                      turn=(conversation(db_url, w.home), 5), usable=lambda: board)
                acts: dict[str, object] = {"for": "Alana", "at": soon(), "what": "lamp off", "tools": ["switch"]}
                made = await call(tools, "remind", {**acts, **given})
                assert not made.is_error, made.content
                assert kept(db_url) is stored
                plain = await call(tools, "remind", {"for": "Alana", "at": soon(), "what": "ferns"})
                assert not plain.is_error, plain.content
                changed = await call(tools, "change_reminder",
                                     {"id": scalar(db_url, "SELECT max(id) FROM wakes"), "tools": ["switch"], **given})
                assert not changed.is_error, changed.content
                assert scalar(db_url, "SELECT payload->>'kind' FROM proposals") == "reminder_change"
                assert kept(db_url) is stored
            finally:
                services.unregister(Proposals)
                await db.close()

    async def watches() -> None:
        async with watch_world(db_url) as w:
            made = await call(w.tools(turn=(1, 5)), "watch",
                              {"kind": "claude_session", "target": "s1", "tools": ["switch"], **given})
            assert not made.is_error, made.content
            assert kept(db_url) is stored

    async def house() -> None:
        async with house_world(db_url) as w:
            made = await w.ask(w.alana, 9, 5, "house_change", op="delete", kind="automation", id="arrive", **given)
            assert not made.is_error, made.content
            assert kept(db_url) is stored

    for scenario in (reminders, watches, house):
        run(scenario())
        scalar(db_url, "DELETE FROM proposals RETURNING 1")


def test_in_her_reaction_at_a_bench_code_says_unasked_whatever_she_says(db_url: str) -> None:
    async def go() -> None:
        home = household(db_url)
        alana = person(db_url, home, "Alana")
        unseen = Unseen(1, home, alana, 0, 1, 1, ())
        async with reminder_world(db_url) as w:
            db = PoolDatabase(db_url, connect_timeout_s=5.0)
            await db.open()
            services.register(Proposals, PostgresProposals(db))
            services.register(Tools, Switchboard())
            try:
                reacting = bench_react_turn.inbound(
                    Unseen(unseen.bench_id, w.home, w.alana, 0, 1, 1, ()), UTC)
                board = Switchboard()
                tools = turn_tools.sources(reacting, turn=(conversation(db_url, w.home), 5),
                                           usable=lambda: board)["reminders"]
                made = await call(tools, "remind", {"for": "Alana", "at": soon(), "what": "lamp off",
                                                    "tools": ["switch"], "unasked": False})
                assert not made.is_error, made.content
                assert kept(db_url) is True
            finally:
                services.unregister(Tools)
                services.unregister(Proposals)
                await db.close()

    run(go())


def test_a_proposal_raised_again_keeps_it(db_url: str) -> None:
    async def go() -> None:
        home = household(db_url)
        alana = person(db_url, home, "Alana")
        first, later = conversation(db_url, home), conversation(db_url, home)
        db = PoolDatabase(db_url, connect_timeout_s=5.0)
        await db.open()
        try:
            store = PostgresProposals(db)
            due = Reminder(home, alana, alana, "ferns", datetime.now(UTC) + timedelta(days=30), None)
            await store.propose(Proposal(home, alana, first, 0, datetime.now(UTC) - timedelta(days=2),
                                         ReminderSchedule(due), unasked=True), 86400.0)
            [found] = await store.of(alana)
            assert await store.resurface(found, later, 1)
            again = await store.pending(alana, later, REMINDERS)
            assert again is not None and again.resurfaced and again.unasked is True
        finally:
            await db.close()

    run(go())
