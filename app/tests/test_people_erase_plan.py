"""The erasure's plan (`ashley.people.erase_steps`): every reference to a person that is not kept has a step, a new one
with none stops it, and only the wiring can start the erasure."""

import ast

import pytest
from ashley.db.database import NullDatabase
from ashley.people.erase import Erasure
from ashley.people.erase_steps import END, NAMED, Uncovered, plan
from ashley.people.references import REFERENCES, Reference
from source_tree import imported

ERASE, STEPS, JOB = "ashley.people.erase", "ashley.people.erase_steps", "ashley.people.erase_job"
WIRING = "ashley.wiring"


def importers(imports: dict[str, set[str]], module: str) -> set[str]:
    return {name for name, names in imports.items() if module in names}


def test_the_erasure_is_built_over_the_real_list_and_ends_with_the_accounts() -> None:
    Erasure(NullDatabase(), 30)
    assert plan(REFERENCES)[-1] is END and plan([])[-1] is END


def test_every_other_reference_that_is_not_kept_has_one_step() -> None:
    carried = [column for step in plan(REFERENCES) for column in step.carries]
    assert sorted(carried) == sorted((r.table, r.column) for r in REFERENCES if r.outcome != "keep")


def test_the_steps_written_by_hand_run_in_this_order() -> None:
    assert [step.name for step in plan(REFERENCES)][:len(NAMED)] == [
        "facts", "wakes", "actions", "messages", "threads", "work", "turns", "participants", "chats",
        "benches", "connections"]


@pytest.mark.parametrize("new", [
    Reference("gifts", "thread", "thread", "delete"), Reference("gifts", "note", "json", "delete"),
    Reference("gifts", "note", "json", "clear"), Reference("gifts", "giver", "key", "by_audience", "turn_heard")])
def test_a_reference_a_plain_statement_cannot_settle_stops_the_plan(new: Reference) -> None:
    with pytest.raises(Uncovered) as raised:
        plan([*REFERENCES, new])
    assert raised.value.columns == ((new.table, new.column),)


def test_only_the_job_imports_the_erasure_and_only_the_wiring_imports_the_job(package_imports: dict[str, set[str]]) -> None:
    """So nothing starts it but the wiring, which starts it under its lease (`test_people_erase_wired`)."""
    assert importers(package_imports, STEPS) == {ERASE}
    assert importers(package_imports, ERASE) == {JOB}
    assert importers(package_imports, JOB) == {WIRING}
    planted = {"ashley.wiring_planted": "from .people import erase_job\n",
               "ashley.tools.planted": "from ..people.erase_job import run\n"}
    assert importers({m: imported(ast.parse(src), m) for m, src in planted.items()}, JOB) == set(planted)
