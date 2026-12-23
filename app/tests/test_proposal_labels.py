"""The names a proposal of hers gives its buttons (`Proposal.yes_label`, `no_label`): kept short and printable where she
makes it, none from a turn that has read outside words or for a card holding two calls, never part of the held call, and
carried to what draws Agree and No thanks only where they are taps."""

from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest

from ashley import services
from ashley.api.work_pending import proposal_item
from ashley.channels import board
from ashley.channels.agree import Waiting, waiting
from ashley.db.pool import PoolDatabase
from ashley.inference.model import ToolCall, ToolSpec
from ashley.senses.postgres_proposals import PostgresProposals
from ashley.senses.proposal_payloads import OUTSIDE
from ashley.senses.proposals import Proposals
from ashley.tools import money_specs, proposal_args, tainted
from ashley.tools.money_config import load as money_config
from ashley.tools.outside import Outside, Standing
from ashley.tools.reminders import ReminderTools
from ashley.tools.tools import Catalogue, Tools
from agree_support import Recording, World, world
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, run, scalar
from contract.memory_support import conversation
from test_house_change import world as house_world
from test_reminder_tools import soon, world as reminder_world
from test_watch_tools import call, world as watch_world
from wake_support import Switchboard

NAMED = {"yes_label": "  Aye  ", "no_label": "Nay"}
NOTE = ToolSpec("money_note", "note", {"type": "object"}, reads=False, outside=False, tier="asks")
TAG = ToolSpec("tag_item", "tag", {"type": "object"}, reads=False, outside=False, tier="asks")


def kept(url: str) -> tuple[str | None, str | None]:
    return (scalar(url, "SELECT yes_label FROM proposals ORDER BY id DESC LIMIT 1"),
            scalar(url, "SELECT no_label FROM proposals ORDER BY id DESC LIMIT 1"))


@pytest.mark.parametrize(("given", "read"), [
    ("x" * proposal_args.LABEL_CHARS, "x" * proposal_args.LABEL_CHARS), ("x" * (proposal_args.LABEL_CHARS + 1), None),
    ("  ", None), ("a\nb", None), ("a\u202eb", None), (7, None), (None, None)])
def test_a_label_is_short_printable_text_or_none(given: object, read: str | None) -> None:
    assert proposal_args.labels({"yes_label": given}, None) == (read, None)


@pytest.mark.parametrize("read_outside", [None, "watch"])
def test_each_tool_that_proposes_keeps_her_labels_unless_the_turn_read_outside_words(
        db_url: str, read_outside: str | None) -> None:
    stored = ("Aye", "Nay") if read_outside is None else (None, None)

    async def reminders() -> None:
        async with reminder_world(db_url) as w:
            db = PoolDatabase(db_url, connect_timeout_s=5.0)
            await db.open()
            services.register(Proposals, PostgresProposals(db))
            try:
                board_ = Switchboard()
                tools = ReminderTools(w.home, w.alana, private=True,
                                      turn=(conversation(db_url, w.home), 5), usable=lambda: board_)
                with tainted.bound(read_outside, None):
                    made = await call(tools, "remind", {"for": "Alana", "at": soon(), "what": "lamp off",
                                                        "tools": ["switch"], **NAMED})
                assert not made.is_error, made.content
                assert kept(db_url) == stored
            finally:
                services.unregister(Proposals)
                await db.close()

    async def watches() -> None:
        async with watch_world(db_url) as w:
            with tainted.bound(read_outside, None):
                made = await call(w.tools(turn=(1, 5)), "watch",
                                  {"kind": "claude_session", "target": "s1", "tools": ["switch"], **NAMED})
            assert not made.is_error, made.content
            assert kept(db_url) == stored

    async def house() -> None:
        async with house_world(db_url) as w:
            with tainted.bound(read_outside, None):
                made = await w.ask(w.alana, 9, 5, "house_change", op="delete", kind="automation", id="arrive", **NAMED)
            assert not made.is_error, made.content
            assert kept(db_url) == stored

    for scenario in (reminders, watches, house):
        run(scenario())
        scalar(db_url, "DELETE FROM proposals RETURNING 1")


@dataclass
class Noting(Recording):
    offered: tuple[ToolSpec, ...] = (NOTE,)
    shown_with: list[dict[str, object]] = field(default_factory=list[dict[str, object]])

    async def catalogue(self) -> Catalogue:
        return Catalogue(self.offered, "")

    async def shown(self, call: ToolCall) -> str | None:
        self.shown_with.append(dict(call.arguments))
        return "note it"


async def held_turn(w: World, source: Tools, read_outside: str | None) -> tuple[Outside, int]:
    thread = await w.conversations.for_thread(w.home, w.thread, "chat", [w.alana], remembered=True, channel="web",
                                              place=None)
    return Outside(source, Standing(w.home, w.alana, True, False), (thread.id, 5), tainted=read_outside), thread.id


@pytest.mark.parametrize("read_outside", [None, "watch"])
def test_a_held_call_names_its_button_only_from_a_turn_that_read_nothing_outside(
        db_url: str, read_outside: str | None) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            source = Noting()
            outside, chat = await held_turn(w, source, read_outside)
            await outside.call(ToolCall("c1", "money_note", {"note": "rent", **NAMED}))
            held = await w.proposals.pending(w.alana, chat, OUTSIDE)
            assert held is not None
            assert (held.yes_label, held.no_label) == (("Aye", "Nay") if read_outside is None else (None, None))
            assert held.payload.calls[0].arguments == {"note": "rent"} and source.shown_with == [{"note": "rent"}]
    run(go())


def test_a_card_holding_two_calls_has_no_label(db_url: str) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            outside, chat = await held_turn(w, Noting(), None)
            await outside.call(ToolCall("c1", "money_note", {"note": "rent", **NAMED}))
            await outside.call(ToolCall("c2", "money_note", {"note": "gas", **NAMED}))
            held = await w.proposals.pending(w.alana, chat, OUTSIDE)
            assert held is not None and len(held.payload.calls) == 2
            assert (held.yes_label, held.no_label) == (None, None)
    run(go())


def test_a_tool_that_was_not_offered_the_labels_keeps_its_own_argument(db_url: str) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            outside, chat = await held_turn(w, Noting(offered=(NOTE, TAG)), None)
            await outside.call(ToolCall("c1", "tag_item", {"yes_label": "Aye"}))
            held = await w.proposals.pending(w.alana, chat, OUTSIDE)
            assert held is not None
            assert held.yes_label is None and held.payload.calls[0].arguments == {"yes_label": "Aye"}
    run(go())


def test_the_page_and_the_board_are_told_the_names_of_both_buttons(db_url: str) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            outside, _ = await held_turn(w, Noting(), None)
            await outside.call(ToolCall("c1", "money_note", {"note": "rent", **NAMED}))
            found = await waiting(w.alana, w.home)
            assert found is not None and found == Waiting(found.id, 5, "Aye", "Nay")
            (pending,) = await board.pending(w.home, w.alana)
            row = proposal_item(pending)
            assert (row.yes_label, row.no_label) == ("Aye", "Nay")
    run(go())


def test_a_house_change_is_listed_with_both_names(db_url: str) -> None:
    async def go() -> None:
        async with house_world(db_url) as w:
            await w.ask(w.alana, 9, 5, "house_change", op="delete", kind="automation", id="arrive", **NAMED)
            (pending,) = await board.pending(w.home, w.alana)
            row = proposal_item(pending)
            assert (row.can_tap, row.yes_label, row.no_label) == (True, "Aye", "Nay")
    run(go())


def test_a_proposal_with_no_tap_sends_no_label() -> None:
    pending = board.Pending(1, "change", datetime.now(UTC), 2, 3, tap=False, yes_label="Aye", no_label="Nay")
    row = proposal_item(pending)
    assert (row.yes_label, row.no_label) == (None, None)


def test_the_two_tools_that_always_ask_offer_the_labels() -> None:
    specs = {s.name: s for s in money_specs.specs(money_config())}
    for name in ("money_categorise", "money_note"):
        assert all(label in str(specs[name].parameters) for label in ("yes_label", "no_label"))
