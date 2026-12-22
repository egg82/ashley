"""Pins the guard on the model-choice writer (`route_choice_write`), mirroring `tests/test_settings_boundary.py`: only
the Usage room's route and the wiring (and the Postgres writer for its own interface) import `RouteChoiceWriter`, so
nothing she does on her own, whether a tool, a channel, the router or a skill, can choose a household's model; the reads
may be imported anywhere."""

import ast

from source_tree import imported
from test_boundaries import PKG
from test_settings_boundary import writers_imported_by

WRITERS = {"ashley.inference.route_choice_write", "ashley.inference.postgres_route_choice_write"}
MAY_IMPORT = {"ashley.api.spend_routes", "ashley.wiring_inference", "ashley.inference.postgres_route_choice_write"}
HER_OWN = ("tools", "channels", "skills", "persona", "memory", "senses", "initiative", "errands", "watches", "runs",
           "conversations", "inference.router", "inference.layered_routes")


def test_only_the_route_the_wiring_and_the_postgres_writer_import_the_writer(package_imports: dict[str, set[str]]) -> None:
    found = writers_imported_by(package_imports, WRITERS)
    assert found, "the gate saw no importer of the writer: it would pass on nothing"
    assert set(found) == MAY_IMPORT, f"importers of the choice writer: {sorted(found)}, allowed {sorted(MAY_IMPORT)}"


def test_nothing_she_does_on_her_own_imports_the_writer(package_imports: dict[str, set[str]]) -> None:
    assert any(m.startswith("ashley.tools.") for m in package_imports), "the tree read held no tools"
    hers = {m for m in writers_imported_by(package_imports, WRITERS) if any(m.startswith(f"ashley.{h}") for h in HER_OWN)}
    assert not hers, sorted(hers)


def test_the_writer_modules_exist_where_the_guard_names_them() -> None:
    for name in WRITERS:
        assert (PKG.parent / (name.replace(".", "/") + ".py")).is_file(), name


def test_the_guard_catches_each_way_of_importing_a_writer_and_leaves_the_reads_alone() -> None:
    planted = {
        "ashley.tools.a": "from ..inference.route_choice_write import RouteChoiceWriter\n",
        "ashley.channels.b": "from ..inference import postgres_route_choice_write\n",
        "ashley.inference.c": "from .route_choice_write import RouteChoiceWriter\n",
        "ashley.tools.deep.d": "import ashley.inference.postgres_route_choice_write\n",
        "ashley.tools.clean": "from ..inference.route_choices import RouteChoiceReads, Choice\n",
        "ashley.tools.household": "from ..inference.household_routes import HouseholdRoutes\n"}
    found = writers_imported_by({m: imported(ast.parse(src), m) for m, src in planted.items()}, WRITERS)
    assert set(found) == {"ashley.tools.a", "ashley.channels.b", "ashley.inference.c", "ashley.tools.deep.d"}
