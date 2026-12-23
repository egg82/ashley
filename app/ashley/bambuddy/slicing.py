"""Slicing through Bambuddy's slicer sidecar, as `ashley.bambuddy.printing.BambuddyPrinting` asks it, read in Bambuddy
v1.3.1 and v1.4.1's source (not in an OpenAPI response schema for the job): whether slicing is on (`use_slicer_api` of
`GET /api/v1/settings/`), the slicer pipelines people saved (`GET /api/v1/slicer-pipelines/`), a slice started with one's
presets (`POST /api/v1/library/files/:id/slice`) and its job read back (`GET /api/v1/slice-jobs/:id`). Bambuddy keeps jobs
in memory and numbers them from 1 again after a restart, so a job naming another file is not this slice. It writes 0 for a
time or weight its slicer did not report, so 0 is unknown."""

from ..connections.model import Opened
from ..printing.model import PrintingFailed, Sliced, SliceRequest, SliceSetup, Slicing
from . import wire
from .queueing import number
from .read import Reader

_FAILED: dict[int, Sliced] = {400: "rejected", 422: "rejected", 403: "refused", 504: "timed_out"}


def known[N: (int, float)](value: N | None) -> N | None:
    return value if value is not None and value > 0 else None


async def _pipelines(reader: Reader, opened: Opened) -> list[wire.Pipeline]:
    got = await reader.get(opened, "/api/v1/slicer-pipelines/", {}, wire.Pipelines)
    if got is None:
        raise PrintingFailed("unrecognised")
    return got.pipelines


async def setups(reader: Reader, opened: Opened) -> tuple[SliceSetup, ...] | None:
    settings = await reader.get(opened, "/api/v1/settings/", {}, wire.SlicerSettings)
    if settings is None:
        raise PrintingFailed("unrecognised")
    if not settings.use_slicer_api:
        return None
    return tuple(SliceSetup(str(p.id), p.name, p.target_model_class,
                            None if p.target_printer_id is None else str(p.target_printer_id))
                 for p in await _pipelines(reader, opened))


async def start(reader: Reader, opened: Opened, request: SliceRequest) -> Slicing:
    file = number(request.file_id)
    chosen = next((p for p in await _pipelines(reader, opened) if str(p.id) == request.setup_id), None)
    if file is None or chosen is None:
        return Slicing("not_found")
    body = chosen.model_dump(include={"printer_preset", "process_preset", "filament_presets", "bed_type",
                                      "filament_map"}, exclude_none=True)
    if request.plate is not None:
        body["plate"] = request.plate
    put = await reader.post(opened, f"/api/v1/library/files/{file}/slice", body, wire.SliceStarted)
    if isinstance(put, str):
        return Slicing(put)
    return Slicing("slicing", job_id=str(put.job_id))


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
