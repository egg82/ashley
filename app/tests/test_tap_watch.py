"""Agreeing by a tap to a proposed watch arms it for real: the thing is read in a stand-in Home Assistant
(`ha_held_support`) and the watch stored with that read as its baseline, once however often it is tapped."""

from datetime import UTC, datetime, timedelta

import pytest
from agree_support import world
from ashley import services
from ashley.channels.agree import AgreeRefused, agree
from ashley.home_assistant.ha_held import SocketStates
from ashley.home_assistant.held_states import HeldStates
from ashley.home_assistant.homes import Homes
from ashley.home_assistant.house_settings import load as load_house
from ashley.senses.proposal_payloads import WatchSchedule
from ashley.senses.wakes import Reminder
from ashley.watches.postgres import PostgresWatches
from ashley.watches.watches import Watches
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, run, scalar
from ha_held_support import SETTINGS, FakeHa, FakeHomes, home_of

DOOR = "binary_sensor.back_door"


def stored(url: str) -> list[object]:
    """Each watch as [person, kind, target, label, brief, state, armed_by, baseline]."""
    return list(scalar(url, "SELECT coalesce(json_agg(json_build_array(person_id, kind, target, label, brief, state, "
                            "armed_by, baseline) ORDER BY id), '[]') FROM watches"))


def test_a_tap_arms_the_proposed_watch_and_a_second_tap_arms_nothing_more(db_url: str) -> None:
    async def go() -> None:
        ha = FakeHa({DOOR: "off"}, {DOOR: "Back door"})
        async with world(db_url) as w, home_of(ha) as home:
            wired = ((Watches, PostgresWatches(w.db)), (Homes, FakeHomes(home, w.home)),
                     (HeldStates, SocketStates(SETTINGS, load_house())))
            for interface, impl in wired:
                services.register(interface, impl)
            try:
                asked = Reminder(w.home, w.alana, w.alana, "the back door", datetime.now(UTC) + timedelta(days=1), None)
                proposal = await w.propose(WatchSchedule(asked, "ha_entity", DOOR, None, None, None, "Say if it opens"))
                assert stored(db_url) == []
                done = await agree(w.tap(proposal))
                assert [c.status for c in done.outcome.calls] == ["ran"]
                armed = [[w.alana, "ha_entity", DOOR, "Back door", "Say if it opens", "armed", "ashley",
                          {DOOR: {"state": "off"}}]]
                assert stored(db_url) == armed
                reads = ha.rest
                assert reads > 0
                with pytest.raises(AgreeRefused) as again:
                    await agree(w.tap(proposal))
                assert again.value.reason == "gone" and stored(db_url) == armed and ha.rest == reads
            finally:
                for interface, _ in wired:
                    services.unregister(interface)
    run(go())
