"""Slicing through Bambuddy's slicer sidecar, as `ashley.bambuddy.printing.BambuddyPrinting` asks it, read in Bambuddy
v1.3.1 and v1.4.1's source (the job is in no OpenAPI response schema): whether slicing is on (`use_slicer_api` of
`GET /api/v1/settings/`), what each connected printer has loaded and its nozzle (`GET /api/v1/slicer/loaded-spools`), the
file's filaments (`GET /api/v1/library/files/:id/filament-requirements`) and the process it was made with (`.../plates`),
the slicer's profiles (`GET /api/v1/slicer/presets`, thousands of them, read once a slice and chosen from by `profiles`),
the slice started (`POST /api/v1/library/files/:id/slice`) and its job read back (`GET /api/v1/slice-jobs/:id`).

A slice with no `bed_type` is cut for the slicer's default, Cool Plate (BambuStudio's `PrintConfig.cpp`,
`curr_bed_type`), and the dialog sends none unless a person picks one. Bambu's PETG, ABS, ASA, PA and PC profiles give the
Cool Plate no temperature (`cool_plate_temp` 0), so such a slice fails; their PLA, PETG, TPU, ABS, ASA, PA and PC profiles
all give the Textured PEI Plate one, so that plate is sent when she names none.

Bambuddy keeps jobs in memory and numbers them from 1 again after a restart, so a job naming another file is not this
slice. It writes 0 for a time or weight its slicer did not report, so 0 is unknown."""

from collections.abc import Mapping
from dataclasses import dataclass

from pydantic import BaseModel

from ..connections.model import Opened
from ..printing.model import (BuildPlate, FedProfile, Placement, PrintingFailed, Sliced, SliceProfiles, SliceRequest,
                              Slicing)
from . import profiles, wire
from .colour import hex_of
from .queueing import number
from .read import Reader

DEFAULT_BED: BuildPlate = "Textured PEI Plate"
_FAILED: dict[int, Sliced] = {400: "rejected", 422: "rejected", 403: "refused", 504: "timed_out"}


def known[N: (int, float)](value: N | None) -> N | None:
    return value if value is not None and value > 0 else None


@dataclass(frozen=True)
class _Fed:
    """One filament she placed, and the tray that holds it."""

    place: Placement
    tray: wire.LoadedTray


@dataclass(frozen=True)
class _Wanted:
    """The file's filaments: how many the slicer is given a profile for, those the plate prints with, and whether the file
    is a 3MF."""

    positions: int
    needed: tuple[int, ...]
    project: bool


async def _read[M: BaseModel](reader: Reader, opened: Opened, path: str, model: type[M],
                              params: Mapping[str, str | int | bool] | None = None) -> M:
    got = await reader.get(opened, path, params or {}, model)
    if got is None:
        raise PrintingFailed("unrecognised")
    return got


async def _wanted(reader: Reader, opened: Opened, file: int, plate: int) -> _Wanted | None:
    """None when the library has no such file. An STL names no filaments, and is printed with one."""
    got = await reader.get(opened, f"/api/v1/library/files/{file}/filament-requirements",
                           {"plate_id": plate, "full_slots": True}, wire.Requirements)
    if got is None:
        return None
    slots = tuple(f.slot_id for f in got.filaments)
    used = tuple(f.slot_id for f in got.filaments if f.used_in_plate is not False)
    return _Wanted(max(slots, default=1), used or slots or (1,), got.filename.lower().endswith(".3mf"))


def _tray(printer: wire.LoadedPrinter, place: Placement) -> wire.LoadedTray | None:
    """The tray of AMS `unit` and `slot`, numbered as `queueing.tray_of` numbers them."""
    if not 1 <= place.unit <= len(printer.ams):
        return None
    return next((t for t in printer.ams[place.unit - 1].trays if t.tray_id == place.slot - 1), None)


def _loaded(printer: wire.LoadedPrinter, wanted: _Wanted, placements: tuple[Placement, ...]) -> list[_Fed] | Slicing:
    placed = {p.need: p for p in placements}
    if extra := tuple(sorted(n for n in placed if n > wanted.positions)):
        return Slicing("no_such_filament", needs=extra)
    if missing := tuple(n for n in wanted.needed if n not in placed):
        return Slicing("missing_slots", needs=missing)
    fed: list[_Fed] = []
    for need, place in sorted(placed.items()):
        tray = _tray(printer, place)
        if tray is None:
            return Slicing("no_such_slot", needs=(need,))
        if tray.exists is False or not tray.tray_type:
            return Slicing("empty_slot", needs=(need,))
        fed.append(_Fed(place, tray))
    return fed


def _nozzle(printer: wire.LoadedPrinter) -> str:
    """The first nozzle's size; a printer that reports none is taken to have Bambu's default, as the dialog takes it."""
    fitted = sorted(printer.nozzles, key=lambda n: n.extruder_id)
    return next((n.diameter for n in fitted if n.diameter), profiles.DEFAULT_NOZZLE)


async def _process(reader: Reader, opened: Opened, file: int, asked: str | None, project: bool, listing: wire.Presets,
                   target: profiles.Target) -> tuple[wire.PresetRef, str] | Slicing:
    offered = profiles.processes(listing, target)
    if not offered:
        return Slicing("no_process_profile")
    if asked is not None:
        named = next(((ref, name) for ref, name, _ in offered if name == asked), None)
        return named or Slicing("unknown_process", processes=tuple(name for _, name, _ in offered))
    made_with = None
    if project:
        made_with = (await _read(reader, opened, f"/api/v1/library/files/{file}/plates", wire.Plates)).embedded_process
    return profiles.default_process(offered, made_with) or Slicing("no_process_profile")


async def _chosen(reader: Reader, opened: Opened, file: int, request: SliceRequest, printer: wire.LoadedPrinter,
                  wanted: _Wanted, fed: list[_Fed]) -> tuple[dict[str, object], SliceProfiles] | Slicing:
    """The slice route's body and what it was made of, or why there is no profile for it."""
    listing = await _read(reader, opened, "/api/v1/slicer/presets", wire.Presets)
    models = (await _read(reader, opened, "/api/v1/slicer/printer-models", wire.PrinterModels)).root
    name = profiles.printer_name(printer.model, _nozzle(printer), models)
    machine = None if name is None else profiles.printer_profile(listing, name)
    if name is None or machine is None:
        return Slicing("no_printer_profile")
    target = profiles.Target(name, models)
    process = await _process(reader, opened, file, request.process, wanted.project, listing, target)
    if isinstance(process, Slicing):
        return process
    picked: dict[int, tuple[wire.PresetRef, str, FedProfile]] = {}
    for one in fed:
        match = profiles.filament(one.tray, listing, target)
        if match is None:
            return Slicing("no_filament_profile", needs=(one.place.need,))
        ref, profile, found = match
        picked[one.place.need] = (ref, hex_of(one.tray.tray_color) or "",
                                  FedProfile(one.place.need, one.place.unit, one.place.slot, profile, found))
    spare = picked[wanted.needed[0]][0]
    bed = request.build_plate or DEFAULT_BED
    every = range(1, wanted.positions + 1)
    body: dict[str, object] = {
        "printer_preset": machine.model_dump(), "process_preset": process[0].model_dump(),
        "filament_presets": [(picked[n][0] if n in picked else spare).model_dump() for n in every],
        "filament_colours": [picked[n][1] if n in picked else "" for n in every], "bed_type": bed}
    if request.plate is not None:
        body["plate"] = request.plate
    return body, SliceProfiles(name, process[1], bed, tuple(picked[n][2] for n in sorted(picked)))


async def start(reader: Reader, opened: Opened, request: SliceRequest) -> Slicing:
    if not (await _read(reader, opened, "/api/v1/settings/", wire.SlicerSettings)).use_slicer_api:
        return Slicing("not_set_up")
    file = number(request.file_id)
    wanted = None if file is None else await _wanted(reader, opened, file, request.plate or 1)
    if file is None or wanted is None:
        return Slicing("not_found")
    spools = await _read(reader, opened, "/api/v1/slicer/loaded-spools", wire.LoadedSpools)
    printer = next((p for p in spools.printers if str(p.id) == request.printer_id), None)
    if printer is None:
        return Slicing("no_printer")
    fed = _loaded(printer, wanted, request.placements)
    if isinstance(fed, Slicing):
        return fed
    chosen = await _chosen(reader, opened, file, request, printer, wanted, fed)
    if isinstance(chosen, Slicing):
        return chosen
    body, used = chosen
    put = await reader.post(opened, f"/api/v1/library/files/{file}/slice", body, wire.SliceStarted)
    if isinstance(put, str):
        return Slicing(put)
    return Slicing("slicing", job_id=str(put.job_id), used=used)


async def job(reader: Reader, opened: Opened, job_id: str, file_id: str) -> Slicing:
    if (wanted := number(job_id)) is None:
        return Slicing("gone")
    got = await reader.get(opened, f"/api/v1/slice-jobs/{wanted}", {}, wire.SliceJob)
    if got is None or str(got.source_id) != file_id:
        return Slicing("gone")
    if got.status == "failed":
        return Slicing("failed" if got.error_status is None else _FAILED.get(got.error_status, "failed"))
    if got.status != "completed":
        return Slicing("slicing", job_id=job_id)
    if got.result is None:
        raise PrintingFailed("unrecognised")
    return Slicing("sliced", file_id=str(got.result.library_file_id),
                   print_seconds=known(got.result.print_time_seconds), grams=known(got.result.filament_used_g))
