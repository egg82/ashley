"""What her commands of a turn did to the bench it is on, shown beside her reply (`Receipts.done`) through
`Landing.closing` over the real Workshop: counted from the bench's accepted commands of that turn that still stand,
headed by the bench's title and naming the bench, which the page links; never a person's commands, another turn's,
an undone one or an undo; on a bench the chat turn's page moved to too; none for a turn whose commands changed
nothing; carried on the wire and into her history."""

from collections.abc import Awaitable, Callable
from dataclasses import replace

import pytest
from ashley import services
from ashley.api.receipt_models import wire_receipts
from ashley.channels.history_receipts import line
from ashley.channels.landing import Landing
from ashley.channels.limits import load as load_limits
from ashley.channels.model import Inbound
from ashley.db.pool import PoolDatabase
from ashley.inference.reply import Reply
from ashley.live.live import Live
from ashley.receipts import Receipt, Receipts
from ashley.workshop import rules as workshop_rules
from ashley.workshop.commands import Add, Edit, Undo
from ashley.workshop.model import By, Owner, Text
from ashley.workshop.postgres import PostgresWorkshop
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import household, person, run
from live_support import FakeLive

XFAIL = pytest.mark.xfail(strict=True, reason="what her commands did to a bench is shown beside her reply")
LIMITS = load_limits()
SAID = Reply(spoken="Done.", text="Done.")
TITLE = "Christmas Lights"


def on_bench(owner: Owner, bench: int) -> Inbound:
    return Inbound(household_id=owner.household_id, thread=f"bench:{bench}", text="go on", kind="brainstorm",
                   medium="text", audience="owner", speaker_id=owner.person_id, shared=False, place=None, channel="web",
                   bench_id=bench)


def in_chat(owner: Owner, bench: int) -> Inbound:
    return replace(on_bench(owner, bench), thread=f"person:{owner.person_id}:web", kind="chat", bench_id=None,
                   moved_to=bench)


async def done(inbound: Inbound, turn: int) -> tuple[Receipt, ...] | None:
    landing = Landing(inbound, (1, turn), LIMITS)
    await landing.closing(SAID)
    return None if landing.receipts is None else landing.receipts.done


async def add(shop: Workshop, owner: Owner, bench: int, by: By, title: str = "n") -> int:
    applied = await shop.apply(owner, bench, Add(by, "note", Text(title, "body")))
    assert applied.outcome == "accepted" and applied.piece_id is not None
    return applied.piece_id


def bench_world(db_url: str, scenario: Callable[[Owner, int, Workshop], Awaitable[None]]) -> None:
    home = household(db_url)
    alana = Owner(home, person(db_url, home))

    async def go() -> None:
        database = PoolDatabase(db_url)
        await database.open()
        services.register(Live, FakeLive())
        services.register(Workshop, PostgresWorkshop(database, workshop_rules.load()))
        try:
            shop = services.get(Workshop)
            bench = await shop.open(alana, TITLE)
            await scenario(alana, bench.id, shop)
        finally:
            await database.close()

    run(go())


@XFAIL
def test_a_turn_that_added_and_edited_shows_one_line_counting_them_and_naming_the_bench(db_url: str) -> None:
    async def scenario(alana: Owner, bench: int, shop: Workshop) -> None:
        hers = By(None, turn=5)
        first = await add(shop, alana, bench, hers)
        await add(shop, alana, bench, hers)
        await add(shop, alana, bench, hers)
        assert (await shop.apply(alana, bench, Edit(hers, first, 1, Text("n", "more")))).outcome == "accepted"
        await add(shop, alana, bench, By(None, turn=6))
        await add(shop, alana, bench, By(alana.person_id))
        assert await done(on_bench(alana, bench), 5) == (
            Receipt("Added 3 pieces and made 1 change on Christmas Lights", bench_id=bench),)
        assert await done(in_chat(alana, bench), 6) == (Receipt("Added 1 piece to Christmas Lights", bench_id=bench),)

    bench_world(db_url, scenario)


@XFAIL
def test_an_undone_command_and_the_undo_count_for_nothing_and_an_edit_alone_is_a_change(db_url: str) -> None:
    async def scenario(alana: Owner, bench: int, shop: Workshop) -> None:
        hers = By(None, turn=7)
        kept = await add(shop, alana, bench, hers)
        taken = await add(shop, alana, bench, hers)
        assert (await shop.apply(alana, bench, Undo(hers, taken))).outcome == "accepted"
        assert await done(on_bench(alana, bench), 7) == (Receipt("Added 1 piece to Christmas Lights", bench_id=bench),)
        edited = By(None, turn=8)
        assert (await shop.apply(alana, bench, Edit(edited, kept, 1, Text("n", "x")))).outcome == "accepted"
        assert await done(on_bench(alana, bench), 8) == (Receipt("Made 1 change on Christmas Lights", bench_id=bench),)

    bench_world(db_url, scenario)


def test_a_turn_whose_commands_changed_nothing_shows_nothing(db_url: str) -> None:
    async def scenario(alana: Owner, bench: int, shop: Workshop) -> None:
        await add(shop, alana, bench, By(alana.person_id))
        assert await done(on_bench(alana, bench), 9) is None
        assert await done(in_chat(alana, bench), 9) is None

    bench_world(db_url, scenario)


@XFAIL
def test_a_bench_line_reaches_the_wire_with_its_bench_and_her_history_by_its_headline() -> None:
    shown = Receipts((Receipt("Added 3 pieces to Christmas Lights", bench_id=61),))
    wired = wire_receipts(shown)
    assert wired is not None and [(r.headline, getattr(r, "bench_id", None)) for r in wired.ran] == [
        ("Added 3 pieces to Christmas Lights", 61)]
    assert line(shown).endswith("Done: Added 3 pieces to Christmas Lights")
    assert Receipts.from_json(shown.to_json()) == shown
