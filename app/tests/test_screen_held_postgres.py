"""A hold on a real database: stored with the bench's piece, kept through her next move, shown in her `screen_read` and
refused her tool with the reason that names it."""

import json

from ashley import services
from ashley.channels.devices import Devices
from ashley.channels.screen_tools import ScreenTools
from ashley.inference.model import ToolCall
from ashley.workshop.commands import Move
from ashley.workshop.model import HER, By, Place
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, run
from screen_bench_support import count, device, household, person, shop
from test_screen_tools import Roster


def call(name: str, **arguments: object) -> ToolCall:
    return ToolCall(f"c-{name}", name, arguments)


def test_a_hold_is_stored_kept_through_her_move_shown_in_screen_read_and_refused_her_tool(db_url: str) -> None:
    home = household(db_url)
    tablet = device(db_url, home)
    alana = person(db_url, home)
    services.register(Devices, Roster(home, (tablet, "other")))

    async def scenario() -> None:
        async with shop(db_url) as (workshop, _):
            services.register(Workshop, workshop)
            held = await workshop.apply_screen(home, tablet, Move(By(alana), 2, Place(1, "small"), held=True))
            assert held.outcome == "accepted"
            assert count(db_url, "SELECT count(*) FROM bench_pieces WHERE held AND piece_id = 2") == 1
            tools = ScreenTools(home, None, tablet)
            assert (await tools.call(call("screen_move", piece_id=1, order=3, size="small"))).is_error is False
            read = json.loads((await tools.call(call("screen_read"))).content)
            assert [(p["id"], p["order"], p.get("held")) for p in read["pieces"]] == [
                (3, 0, None), (2, 1, True), (4, 2, None), (1, 3, None)]
            for refused in (call("screen_move", piece_id=2, order=0, size="small"), call("screen_remove", piece_id=2)):
                got = await tools.call(refused)
                assert got.is_error and got.content.startswith("held")
            assert (await workshop.apply_screen(home, tablet, Move(HER, 2, Place(0, "small")))).outcome == "held"

    run(scenario())
