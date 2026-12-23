"""The kiosk glance's shared list: the to-do list a person picked in Home Assistant's `glance_lists` setting, its open
items only, read through the to-do port from the household's own connections; none picked, not connected, unreadable
and empty are each said apart."""

import asyncio
from collections.abc import Iterator
from typing import Any

import pytest
from ashley import services
from ashley.api.kiosk import kiosk_glance
from ashley.channels.model import Device
from ashley.channels.kiosk import glance
from ashley.channels.kiosk.glance import SharedList, shared_list
from ashley.connections.connections import Connections
from ashley.connections.model import Port
from ashley.connections.settings import SettingValues
from ashley.connections.settings_read import NullSettingsReader, SettingsReader
from ashley.home_assistant.homes import Homes
from ashley.home_assistant.todos import NAME, HaTodos
from ashley.people.people import People
from ashley.senses.presence import Presence
from ashley.services import Service
from ashley.todos.routed import RoutedTodos
from ashley.todos.todos import Todos
from homes_support import AnyHousehold
from house_double_support import MemoryHouse, state
from money_support import HeldConnections
from respond_support import HOME, FakePeople, FakePresence

SHOPPING, PRIVATE = "todo.zq_shopping", "todo.zq_surprises"
_SERVICES: tuple[type[Service], ...] = (Connections, Homes, Todos, SettingsReader, People, Presence)


class Picked(NullSettingsReader):
    def __init__(self) -> None:
        self.lists: list[str] = [SHOPPING]
        self.off: frozenset[str] = frozenset()

    async def of(self, household_id: int, port: Port) -> SettingValues:
        return {"glance_lists": list(self.lists)}

    async def ports_off(self, household_id: int) -> dict[int, frozenset[str]]:
        return {1: self.off}


class Held:
    def __init__(self) -> None:
        self.house = MemoryHouse()
        self.connections = HeldConnections()
        self.settings = Picked()
        self.house.things = [state(SHOPPING, "Shopping", "3"), state(PRIVATE, "Surprises", "1")]
        self.items(_item("Oat milk"), _item("Rye bread", "completed"), _item("Bin bags"))
        self.house.returns["todo.get_items"][PRIVATE] = {"items": [_item("Zq present")]}

    def items(self, *rows: dict[str, str]) -> None:
        self.house.returns["todo.get_items"] = {SHOPPING: {"items": list(rows)}}


def _item(summary: str, status: str = "needs_action") -> dict[str, str]:
    return {"summary": summary, "uid": summary, "status": status}


@pytest.fixture
def held() -> Iterator[Held]:
    made = Held()
    services.register(Connections, made.connections)
    services.register(Homes, AnyHousehold(made.house))
    services.register(Todos, RoutedTodos({NAME: HaTodos()}))
    services.register(SettingsReader, made.settings)
    services.register(People, FakePeople())
    services.register(Presence, FakePresence(frozenset()))
    yield made
    for interface in _SERVICES:
        services.unregister(interface)


@pytest.fixture
def connected(held: Held) -> Held:
    held.connections.connect(HOME.id, "http://ha.test", "k", NAME)
    return held


def _read() -> Any:
    return asyncio.run(shared_list(HOME.id))


def test_only_the_picked_lists_open_items_are_shown(connected: Held) -> None:
    assert _read() == SharedList("Shopping", ("Oat milk", "Bin bags"), 0)
    assert [done[3] for done in connected.house.done] == [(SHOPPING,)]


def test_nothing_is_read_until_a_person_picks_a_list(connected: Held) -> None:
    connected.settings.lists = []
    assert _read() == "not_picked"
    assert connected.house.done == []


def test_a_persons_own_connection_is_never_read(held: Held) -> None:
    held.connections.connect(HOME.id, "http://ha.test", "k", NAME, person_id=7)
    assert _read() == "not_connected"
    assert held.house.done == []


def test_no_connection_and_the_port_switched_off_are_not_connected(held: Held) -> None:
    assert _read() == "not_connected"
    held.connections.connect(HOME.id, "http://ha.test", "k", NAME)
    held.settings.off = frozenset({"todo"})
    assert _read() == "not_connected"


def test_a_list_with_nothing_open_is_empty(connected: Held) -> None:
    connected.items(_item("Rye bread", "completed"))
    assert _read() == SharedList("Shopping", (), 0)


def test_a_house_that_does_not_answer_is_unknown(connected: Held) -> None:
    connected.house.down = True
    assert _read() == "unknown"


def test_a_picked_list_gone_from_the_house_is_unknown(connected: Held) -> None:
    connected.settings.lists = ["todo.zq_gone"]
    assert _read() == "unknown"


def test_items_in_another_shape_are_unknown(connected: Held) -> None:
    connected.house.returns["todo.get_items"] = {SHOPPING: {}}
    assert _read() == "unknown"


def test_connections_that_cannot_be_read_are_unknown(connected: Held) -> None:
    connected.connections.down = True
    assert _read() == "unknown"


def test_a_house_that_hangs_is_given_up_on(connected: Held, monkeypatch: pytest.MonkeyPatch) -> None:
    async def hang() -> Any:
        await asyncio.sleep(30)

    monkeypatch.setattr(glance, "LIST_WAIT_S", 0.05)
    monkeypatch.setattr(connected.house, "states", hang)
    assert _read() == "unknown"


def test_items_past_the_bound_are_counted_not_shown(connected: Held) -> None:
    connected.items(*(_item(f"Thing {n}") for n in range(glance.MAX_ITEMS + 6)), _item("Ticked", "completed"))
    assert _read() == SharedList("Shopping", tuple(f"Thing {n}" for n in range(glance.MAX_ITEMS)), 6)


def test_the_glance_route_carries_the_list_and_nothing_of_who_added_to_it(connected: Held) -> None:
    connected.items({**_item("Oat milk"), "description": "zq added by Alana"})
    body = asyncio.run(kiosk_glance(Device(7, HOME.id, "hall tablet", "hallway", "present", "text", "chat"))).model_dump()
    assert (body["shared_list_state"], body["shared_list"]) == (
        "shown", {"title": "Shopping", "open_items": ["Oat milk"], "more_open": 0})
    assert "zq added" not in str(body)
