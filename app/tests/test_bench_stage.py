"""Her `bench_stage` over the real Workshop and open-screens record: it moves the bench view of one chat, on the owner's
own screens, only when one is in the foreground, and changes nothing on the bench."""

import json
from dataclasses import replace
from uuid import uuid4

from ashley import services
from ashley.channels.chat_turns import on_chat
from ashley.channels.turn_tools import sources
from ashley.db.pool import PoolDatabase
from ashley.inference.model import ToolCall, ToolResult
from ashley.live.events import BenchStaged, DeviceViewer, Shown, Viewer, decode, encode, shown_to
from ashley.live.live import Live
from ashley.live.postgres_screens import PostgresScreens
from ashley.live.screens import Screens
from ashley.tools.bench_stage import BenchStageTools
from ashley.workshop import rules as workshop_rules
from ashley.workshop.commands import Add, Archive
from ashley.workshop.model import HER, Owner, Text
from ashley.workshop.postgres import PostgresWorkshop
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import household, person, run
from live_support import FakeLive

CHAT = 7


def test_a_stage_survives_the_wire_and_is_shown_to_its_owner_alone() -> None:
    for piece in (4, None):
        staged = BenchStaged(Shown(1, 10), CHAT, piece)
        assert decode(encode(staged)) == staged
    assert shown_to(staged, Viewer(1, 10)) and not shown_to(staged, Viewer(1, 11))
    assert not shown_to(staged, DeviceViewer(1, 7))


def test_only_a_chats_own_bench_offers_the_stage() -> None:
    chat = on_chat(1, 1, CHAT, 4, "show it")
    assert "stage" in sources(chat)
    assert "stage" not in sources(on_chat(1, 1, CHAT, None, "show it"))
    project_talk = sources(replace(chat, chat_id=None))
    assert "bench" in project_talk and "stage" not in project_talk


def test_she_moves_the_stage_of_the_view_that_is_open(db_url: str) -> None:
    home = household(db_url)
    alana = Owner(home, person(db_url, home))
    sam = person(db_url, home, "Sam")
    live = FakeLive()

    async def scenario() -> None:
        database = PoolDatabase(db_url)
        await database.open()
        services.register(Live, live)
        services.register(Workshop, PostgresWorkshop(database, workshop_rules.load()))
        services.register(Screens, PostgresScreens(database))
        try:
            shop, screens = services.get(Workshop), services.get(Screens)
            bench = await shop.open(alana, "garage")
            for title in ("bracket", "shelf", "gone"):
                await shop.apply(alana, bench.id, Add(HER, "note", Text(title, "x"), "small"))
            await shop.apply(alana, bench.id, Archive(HER, 3))
            tool = BenchStageTools(home, alana.person_id, bench.id, CHAT)

            async def ask(**args: object) -> ToolResult:
                return await tool.call(ToolCall("c", "bench_stage", args))

            mine, other, theirs = str(uuid4()), str(uuid4()), str(uuid4())
            await screens.opened(home, alana.person_id, mine)
            await screens.opened(home, alana.person_id, other)
            await screens.opened(home, sam, theirs)
            await screens.person_visible(alana.person_id, other, True, CHAT + 1)
            await screens.person_visible(sam, theirs, True, CHAT)
            await screens.person_visible(alana.person_id, mine, False, CHAT)
            unseen = await ask(piece_id=1)
            assert unseen.is_error and unseen.content.startswith("no_view:") and f"/chat/{CHAT}/bench" in unseen.content
            await screens.person_visible(alana.person_id, mine, True, CHAT)
            before = (await shop.read(alana, bench.id)).changes
            for args, on in (({"piece_id": 1}, 1), ({}, "newest")):
                got = await ask(**args)
                assert not got.is_error and json.loads(got.content) == {"on_stage": on, "screens": 1}
            assert [(e.shown.person_id, e.chat_id, e.piece_id) for e in live.published if isinstance(e, BenchStaged)
                    ] == [(alana.person_id, CHAT, 1), (alana.person_id, CHAT, None)]
            assert (await shop.read(alana, bench.id)).changes == before
            for missing in (3, 99):
                refused = await ask(piece_id=missing)
                assert refused.is_error and refused.content.startswith("no_such_piece:")
            for bad in ({"piece_id": "bracket"}, {"piece_id": True}, {"title": "bracket"}):
                assert (await ask(**bad)).content.startswith("bad_arguments:")
            await screens.person_visible(alana.person_id, mine, True)
            assert (await ask()).content.startswith("no_view:")
            assert len([e for e in live.published if isinstance(e, BenchStaged)]) == 2
        finally:
            services.unregister(Screens)
            await database.close()

    run(scenario())
