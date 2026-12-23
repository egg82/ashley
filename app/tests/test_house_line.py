"""The line a change in the house comes to for the household: the house's names and the states the call reports, never an
argument, bounded in names and in length, and nothing claimed changed that the house did not report."""

from ashley.home_assistant.house import State
from ashley.tools.house_line import NAME_CHARS, of
from house_double_support import state
from test_house_tools import call, house, tools


def lamp(name: str, value: str = "off") -> State:
    return state(f"light.{len(name)}", name, value)


def test_it_names_what_changed_and_to_what_and_counts_the_rest() -> None:
    assert of([lamp("Porch")], []) == "Porch off"
    assert of([lamp("Porch"), lamp("Door", "locked")], []) == "Porch off and Door locked"
    assert of([lamp(n) for n in ("A", "B", "C", "D", "E")], []) == "A off, B off, C off and 2 more"


def test_a_state_that_could_be_somebodys_words_is_not_repeated() -> None:
    for value in ("buy the zq present", "3", "2026-12-23T03:00:00+00:00", "heat"):
        assert of([lamp("Note", value)], []) == "Note changed"


def test_nothing_reported_changed_says_so() -> None:
    assert of([], ["Hall"]) == "No change reported for Hall"
    assert of([lamp("Porch")], ["Hall", "Rack"]) == "Porch off; no change reported for Hall and Rack"
    assert of([], []) == "No change reported in the house"


def test_a_long_name_is_cut() -> None:
    long = "Lamp " * 40
    assert of([lamp(long)], []) == f"{long[:NAME_CHARS - 1]}… off"


def test_house_do_hands_the_line_on_its_result_and_keeps_arguments_out_of_it() -> None:
    got = call(tools(house()), "house_do", action="light.turn_on", name="Porch String", data={"brightness_pct": 37})
    assert got.household_line == "Porch String on"
    assert call(tools(house()), "house_do", action="light.turn_on", name="nothing here").household_line is None
