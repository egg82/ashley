"""The erasure's plan (`ashley.people.erase_steps`): it is not built while any reference to a person has no step, which
references those still are, and that nothing can start the erasure before then."""

import ast

import pytest
from ashley.db.database import NullDatabase
from ashley.people.erase import Erasure
from ashley.people.erase_steps import NAMED, NOT_BUILT, Uncovered, plan
from ashley.people.references import Reference
from people_erase_support import BUILT
from source_tree import imported

ERASE, STEPS = "ashley.people.erase", "ashley.people.erase_steps"


def importers(imports: dict[str, set[str]], module: str) -> set[str]:
    return {name for name, names in imports.items() if module in names}


def test_the_references_with_no_step_yet_are_these_and_stop_the_erasure() -> None:
    assert sorted(f"{table}.{column}" for table, column in NOT_BUILT) == [
        "accounts.person_id", "automation_shadows.person_id", "bench_commands.person_id", "benches.owner_id",
        "connections.person_id"]
    with pytest.raises(Uncovered) as raised:
        Erasure(NullDatabase(), 30)
    assert sorted(raised.value.columns) == sorted(NOT_BUILT)


def test_every_other_reference_that_is_not_kept_has_one_step() -> None:
    carried = [column for step in plan(BUILT) for column in step.carries]
    assert sorted(carried) == sorted((r.table, r.column) for r in BUILT if r.outcome != "keep")


def test_the_steps_written_by_hand_run_in_this_order() -> None:
    assert [step.name for step in plan(BUILT)][:len(NAMED)] == [
        "facts", "fact_owners", "wakes", "messages", "threads", "work", "turns", "participants", "chats"]


@pytest.mark.parametrize("new", [
    Reference("gifts", "thread", "thread", "delete"), Reference("gifts", "note", "json", "delete"),
    Reference("gifts", "note", "json", "clear"), Reference("gifts", "giver", "key", "by_audience", "turn_heard")])
def test_a_reference_a_plain_statement_cannot_settle_stops_the_plan(new: Reference) -> None:
    with pytest.raises(Uncovered) as raised:
        plan([*BUILT, new])
    assert raised.value.columns == ((new.table, new.column),)


def test_nothing_imports_the_erasure_so_nothing_can_start_it(package_imports: dict[str, set[str]]) -> None:
    assert importers(package_imports, STEPS) == {ERASE}, "the gate must see the one import there is"
    assert importers(package_imports, ERASE) == set()
    planted = {"ashley.wiring_planted": "from .people.erase import Erasure\n",
               "ashley.tools.planted": "from ..people import erase\n"}
    assert importers({m: imported(ast.parse(src), m) for m, src in planted.items()}, ERASE) == set(planted)
