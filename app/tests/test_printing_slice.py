"""`printing_slice` through `PrintSliceTools` and the Bambuddy adapter, against a fake Bambuddy whose bodies are the ones
its source builds (`LoadedSpoolsResponse`, `UnifiedPresetsResponse`, the slice route's 202, `GET /slice-jobs/{id}`): the
printer and AMS slots she names decide the profiles, by the Slice dialog's order of evidence, a finished slice gives the
sliced file with its print time and filament, and whatever stops one from starting is its own outcome."""

import asyncio
import json
from collections.abc import Iterator
from dataclasses import replace

import pytest
from ashley import services
from ashley.bambuddy.client import Bambuddy
from ashley.bambuddy.printing import BambuddyPrinting
from ashley.connections.connections import Connections
from ashley.inference.model import ToolCall, ToolResult
from ashley.printing.printing import Printing
from ashley.tools import printing_config
from ashley.tools.printing_queue_specs import SLICE
from ashley.tools.printing_slice import PrintSliceTools
from bambuddy_support import (FakeBambuddy, held, loaded, presets, profile, slice_job, sliced, spools_loaded, tier,
                              trays)

HOME = 10
CONFIG = replace(printing_config.load(), slice_wait_s=0.2, slice_poll_s=0.01)
NEEDS = "/api/v1/library/files/2/filament-requirements"
PLATES = "/api/v1/library/files/2/plates"
SPOOLS = "/api/v1/slicer/loaded-spools"
PRESETS = "/api/v1/slicer/presets"
STL: dict[str, object] = {"file_id": 2, "filename": "stand.stl", "filaments": []}


@pytest.fixture
def fake() -> Iterator[FakeBambuddy]:
    """File 2 is an STL unless a test gives it filaments."""
    found = FakeBambuddy()
    found.answers[NEEDS] = STL
    services.register(Connections, held(HOME))
    services.register(Bambuddy, found.client())
    services.register(Printing, BambuddyPrinting())
    yield found


def said(**arguments: object) -> ToolResult:
    return said_in(HOME, arguments)


def said_in(household: int, arguments: dict[str, object]) -> ToolResult:
    async def go() -> ToolResult:
        return await PrintSliceTools(household, CONFIG).call(ToolCall("c", SLICE, arguments))
    return asyncio.run(go())


def fed(need: int, slot: int, unit: int = 1) -> dict[str, int]:
    return {"need": need, "unit": unit, "slot": slot}


def asked(slot: int = 1, **more: object) -> ToolResult:
    """One slice of file 2 on the printer, its one filament from `slot`."""
    return said_in(HOME, {"file_id": "2", "printer_id": "1", "slots": [fed(1, slot)], **more})


def outcome(result: ToolResult) -> str:
    return result.content.split(":", 1)[0] if result.is_error else json.loads(result.content)["outcome"]


def used(result: ToolResult) -> tuple[str, str]:
    """The one filament's profile, and how it was found."""
    one, = json.loads(result.content)["filaments"]
    return one["profile"], one["chosen_by"]


def project(*slots: tuple[int, bool]) -> dict[str, object]:
    return {"file_id": 2, "filename": "stand.3mf", "filaments": [
        {"slot_id": n, "type": "PLA", "color": "#112233", "used_grams": 1.0, "used_in_plate": on} for n, on in slots]}


def standard(name: str) -> dict[str, str]:
    return {"source": "standard", "id": name}


@pytest.mark.changes("printing_slice")
def test_the_slot_she_names_slices_and_the_body_and_answer_say_with_what(fake: FakeBambuddy) -> None:
    fake.jobs = [slice_job("running"), sliced()]
    got = asked(2)
    assert json.loads(got.content) == {
        "outcome": "sliced", "file_id": "9", "print_seconds": 1427, "grams": 8.94,
        "printer_profile": "Bambu Lab X1 Carbon 0.4 nozzle", "process_profile": "0.20mm Standard @BBL X1C",
        "build_plate": "Textured PEI Plate",
        "filaments": [{"need": 1, "unit": 1, "slot": 2, "profile": "Generic PETG @BBL X1C", "chosen_by": "generic"}]}
    assert got.changed
    assert fake.slices == [(2, {
        "printer_preset": standard("Bambu Lab X1 Carbon 0.4 nozzle"),
        "process_preset": standard("0.20mm Standard @BBL X1C"),
        "filament_presets": [standard("Generic PETG @BBL X1C")], "filament_colours": ["#00FF00"],
        "bed_type": "Textured PEI Plate"})]
    reads = [path for path, _, _ in fake.seen]
    assert reads.count(PRESETS) == 1
    assert next(params for path, params, _ in fake.seen if path == NEEDS) == {"plate_id": "1", "full_slots": "true"}


def test_the_slots_saved_profile_comes_first(fake: FakeBambuddy) -> None:
    assert used(asked(1)) == ("Acme PLA Silk @BBL X1C", "saved_profile")
    assert fake.slices[0][1]["filament_presets"] == [{"source": "cloud", "id": "PFUSacme1"}]


def test_a_saved_profile_the_listing_lacks_is_looked_up_by_its_name_then_by_material(fake: FakeBambuddy) -> None:
    fake.answers[SPOOLS] = spools_loaded(loaded(0, "PLA", "Pacme01", saved=("cloud", "PFUSgone", "Acme PLA Silk")),
                                         loaded(1, "PLA", "Pacme02", saved=("cloud", "PFUSgone2", "Acme PLA Matte")))
    assert used(asked(1)) == ("Acme PLA Silk @BBL X1C", "name")
    assert used(asked(2)) == ("Generic PLA @BBL X1C", "generic")
    assert "PFUSgone" not in json.dumps(fake.slices)


def test_a_bambu_spool_is_found_by_its_brand_text(fake: FakeBambuddy) -> None:
    assert used(asked(4)) == ("Bambu PLA Basic @BBL X1C", "name")


def test_a_saved_profile_of_a_slot_since_set_to_another_filament_is_not_used(fake: FakeBambuddy) -> None:
    stale = loaded(0, "PLA", "GFL99", saved=("cloud", "PFUSacme1", "Acme PLA Silk"))
    saved = stale["saved_preset"]
    assert isinstance(saved, dict)
    saved["tray_info_idx"] = "Pacme01"
    fake.answers[SPOOLS] = spools_loaded(stale)
    assert used(asked(1)) == ("Generic PLA @BBL X1C", "generic")


def test_another_nozzle_takes_only_that_nozzles_profiles(fake: FakeBambuddy) -> None:
    fake.answers[SPOOLS] = spools_loaded(*trays(), nozzle="0.2")
    body = json.loads(asked(1).content)
    assert (body["printer_profile"], body["process_profile"], body["filaments"][0]["profile"]) == (
        "Bambu Lab X1 Carbon 0.2 nozzle", "0.20mm Standard @BBL X1C 0.2 nozzle", "Generic PLA @BBL X1C 0.2 nozzle")
    assert outcome(asked(2)) == "no_filament_profile"


def test_a_profile_of_another_material_is_not_taken_by_its_name(fake: FakeBambuddy) -> None:
    fake.answers[SPOOLS] = spools_loaded(loaded(0, "PETG", "Pacme01", saved=("cloud", "PFUSgone", "Acme PLA Silk")))
    assert used(asked(1)) == ("Generic PETG @BBL X1C", "generic")


def test_an_empty_slot_a_missing_one_and_a_material_with_no_profile_start_nothing(fake: FakeBambuddy) -> None:
    fake.answers[SPOOLS] = spools_loaded(*trays()[:3], loaded(3, "PC", "GFC99"))
    for slot, unit, want in ((3, 1, "empty_slot"), (5, 1, "no_such_slot"), (1, 2, "no_such_slot"),
                             (4, 1, "no_filament_profile")):
        got = said(file_id="2", printer_id="1", slots=[fed(1, slot, unit)])
        assert (outcome(got), "(filament 1)" in got.content, got.changed) == (want, True, False)
    assert fake.slices == []


def test_every_filament_the_plate_prints_with_needs_a_slot(fake: FakeBambuddy) -> None:
    fake.answers[NEEDS] = project((1, True), (2, True))
    got = asked(1)
    assert outcome(got) == "missing_slots" and "(filament 2)" in got.content
    assert fake.slices == []
    assert outcome(said(file_id="2", printer_id="1", slots=[fed(1, 1), fed(2, 2), fed(3, 2)])) == "no_such_filament"
    body = json.loads(said(file_id="2", printer_id="1", slots=[fed(2, 1), fed(1, 2)], plate=2).content)
    assert [(f["need"], f["slot"], f["profile"]) for f in body["filaments"]] == [
        (1, 2, "Generic PETG @BBL X1C"), (2, 1, "Acme PLA Silk @BBL X1C")]
    sent = fake.slices[0][1]
    assert sent["filament_presets"] == [standard("Generic PETG @BBL X1C"), {"source": "cloud", "id": "PFUSacme1"}]
    assert (sent["filament_colours"], sent["plate"]) == (["#00FF00", "#FF0000"], 2)


def test_a_project_filament_the_plate_does_not_print_with_needs_none(fake: FakeBambuddy) -> None:
    fake.answers[NEEDS] = project((1, False), (2, True), (3, False))
    assert outcome(said(file_id="2", printer_id="1", slots=[fed(2, 2)])) == "sliced"
    sent = fake.slices[0][1]
    assert sent["filament_presets"] == [standard("Generic PETG @BBL X1C")] * 3
    assert sent["filament_colours"] == ["", "#00FF00", ""]


def test_the_default_process_is_the_files_own_or_its_namesake(fake: FakeBambuddy) -> None:
    fake.answers[NEEDS] = project((1, True))
    fake.answers[PRESETS] = presets() | {"standard": tier(
        [profile("Bambu Lab X1 Carbon 0.4 nozzle")],
        [profile(n) for n in ("0.16mm High Quality @BBL X1C", "0.16mm Optimal @BBL X1C", "0.24mm Draft @BBL X1C")],
        [profile("Generic PLA @BBL X1C", material="PLA")])}
    fake.answers[PLATES] = {"embedded_process": "0.16mm Optimal @BBL P1P"}
    assert json.loads(asked(1).content)["process_profile"] == "0.16mm Optimal @BBL X1C"
    fake.answers[PLATES] = {"embedded_process": "0.23mm Mine"}
    assert json.loads(asked(1).content)["process_profile"] == "0.24mm Draft @BBL X1C"


def test_a_named_process_is_used_and_a_wrong_name_answers_with_the_printers_names(fake: FakeBambuddy) -> None:
    body = json.loads(asked(1, process="0.08mm Extra Fine @BBL X1C").content)
    assert body["process_profile"] == "0.08mm Extra Fine @BBL X1C"
    got = asked(1, process="0.20mm Standard @BBL P1P")
    assert outcome(got) == "unknown_process"
    assert got.content.split("leave it out: ", 1)[1] == (
        "0.08mm Extra Fine @BBL X1C; 0.16mm Optimal @BBL X1C; 0.20mm Standard @BBL X1C; 0.24mm Draft @BBL X1C")
    assert len(fake.slices) == 1


def test_the_build_plate_she_gives_is_sent_and_said(fake: FakeBambuddy) -> None:
    assert json.loads(asked(1, build_plate="Cool Plate").content)["build_plate"] == "Cool Plate"
    assert fake.slices[0][1]["bed_type"] == "Cool Plate"
    assert outcome(asked(1, build_plate="Glass")) == "bad_arguments"


def test_a_printer_or_nozzle_the_slicer_cannot_serve_is_said(fake: FakeBambuddy) -> None:
    assert outcome(said(file_id="2", printer_id="8", slots=[fed(1, 1)])) == "no_printer"
    fake.answers[SPOOLS] = spools_loaded(*trays(), nozzle="0.6")
    assert outcome(asked(1)) == "no_printer_profile"
    bare = presets()
    bare["standard"] = tier([profile("Bambu Lab X1 Carbon 0.4 nozzle")])
    fake.answers[PRESETS] = bare
    fake.answers[SPOOLS] = spools_loaded(*trays())
    assert outcome(asked(1)) == "no_process_profile"
    assert fake.slices == []


@pytest.mark.parametrize("zero", [True, False])
def test_a_time_or_weight_the_slicer_did_not_report_is_unknown(fake: FakeBambuddy, zero: bool) -> None:
    done = sliced(0, 0.0)
    if not zero:
        done["result"] = {"library_file_id": 9}
    fake.jobs = [done]
    body = json.loads(asked().content)
    assert (body["print_seconds"], body["grams"]) == ("unknown", "unknown")


def test_a_slice_past_the_wait_is_still_going_and_is_read_by_its_job_without_starting_another(fake: FakeBambuddy) -> None:
    fake.jobs = [slice_job("running")]
    got = asked()
    body = json.loads(got.content)
    assert (body["outcome"], body["file_id"], body["job_id"]) == ("slicing", "2", "1")
    assert body["filaments"][0]["chosen_by"] == "saved_profile"
    assert got.changed
    fake.jobs = [sliced()]
    again = said(file_id="2", job_id="1")
    assert (outcome(again), again.changed, len(fake.slices)) == ("sliced", False, 1)


def test_no_slicer_is_said_and_starts_nothing(fake: FakeBambuddy) -> None:
    fake.answers["/api/v1/settings/"] = {"use_slicer_api": False}
    assert outcome(asked()) == "not_set_up"
    assert fake.slices == []


@pytest.mark.parametrize(("status", "want"), [(400, "rejected"), (403, "refused"), (504, "timed_out"),
                                              (502, "failed"), (500, "failed")])
def test_a_failed_job_says_what_kind_of_failure(fake: FakeBambuddy, status: int, want: str) -> None:
    fake.jobs = [slice_job("failed", error_status=status, error_detail="stand.stl does not fit")]
    got = asked()
    assert outcome(got) == want
    assert ".stl" not in got.content


def test_a_job_bambuddy_forgot_or_gave_to_another_file_is_gone(fake: FakeBambuddy) -> None:
    fake.jobs = []
    assert outcome(said(file_id="2", job_id="1")) == "gone"
    fake.jobs = [slice_job("completed", source=3)]
    assert outcome(said(file_id="2", job_id="1")) == "gone"


def test_what_bambuddy_turns_away_at_the_start_is_typed(fake: FakeBambuddy) -> None:
    assert outcome(said(file_id="77", printer_id="1")) == "not_found"
    fake.unsliceable = {2}
    assert outcome(asked()) == "rejected"
    fake.forbidden = {"/api/v1/library/files/2/slice"}
    assert outcome(asked()) == "refused"
    assert outcome(said_in(HOME + 1, {"file_id": "2", "printer_id": "1"})) == "not_connected"
    assert outcome(said(file_id="x")) == "bad_arguments"
    assert outcome(said(file_id="2")) == "bad_arguments"


def test_it_is_judged_returns_no_outside_text_and_is_offered_only_with_a_manager(fake: FakeBambuddy) -> None:
    async def specs(household: int) -> tuple[object, ...]:
        offered = (await PrintSliceTools(household, CONFIG).catalogue()).specs
        return tuple((s.name, s.reads, s.outside, s.tier) for s in offered)

    assert asyncio.run(specs(HOME)) == ((SLICE, False, False, "judged"),)
    assert asyncio.run(specs(HOME + 1)) == ()
