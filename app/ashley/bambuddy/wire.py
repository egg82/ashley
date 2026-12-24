"""The parts of Bambuddy's JSON bodies she reads, as its OpenAPI document (v1.3.1) writes them: `PrinterResponse`,
`PrinterStatus` with its `AMSUnit`, `AMSTray` and `HMSErrorResponse`, `SpoolResponse` (the shape the spoolman inventory
routes document as `InventorySpool`), `SpoolmanSlotAssignmentEnriched`, `FileListResponse`, `FileUploadResponse`, `PrintQueueItemResponse` (with
`PrinterStatus.current_archive_id`, both read from Bambuddy v1.3.1's source), `ArchiveResponse` (the
print archive, whose `timelapse_path` says it holds a timelapse and whose `status` and `completed_at` say how and when the print ended; Bambuddy writes `completed_at` in UTC and stores it with no zone), `ThumbnailResponse` and the stream token's body; and for slicing, `AppSettings`, `LoadedSpoolsResponse`, `UnifiedPresetsResponse`, the printer models, a file's plates, the slice route's answer and the slice job's body, read from v1.3.1's and v1.4.1's source. The document gives
`GET /printers/`, the spoolman inventory spools and a file's filament requirements no response schema; those are read as
the shapes its descriptions name, every field they might leave out optional. Fields she does not read are ignored.
`parsed` turns a body into one of these or raises BambuddyFailed (`not_bambuddy`)."""

from datetime import datetime
from typing import Literal, TypeVar

from pydantic import BaseModel, RootModel, ValidationError

from .client import BambuddyFailed


class Printer(BaseModel):
    id: int
    name: str
    model: str | None = None
    is_active: bool = True


class Printers(RootModel[list[Printer]]):
    pass


class Tray(BaseModel):
    id: int
    tray_color: str | None = None
    tray_type: str | None = None
    remain: int | None = None
    exists: bool | None = None


class Unit(BaseModel):
    id: int
    humidity: int | None = None
    tray: list[Tray] = []


class Hms(BaseModel):
    code: str
    attr: int | None = None
    full_code: str | None = None
    description: str | None = None


class Status(BaseModel):
    id: int
    name: str
    connected: bool
    state: str | None = None
    subtask_name: str | None = None
    current_print: str | None = None
    progress: float | None = None
    remaining_time: int | None = None
    layer_num: int | None = None
    total_layers: int | None = None
    hms_errors: list[Hms] = []
    current_archive_id: int | None = None
    previous_tray: int | None = None
    ams: list[Unit] = []


class Assignment(BaseModel):
    printer_id: int
    ams_id: int
    tray_id: int
    spoolman_spool_id: int


class Assignments(RootModel[list[Assignment]]):
    pass


class Spool(BaseModel):
    id: int
    material: str | None = None
    brand: str | None = None
    color_name: str | None = None
    rgba: str | None = None
    label_weight: int | None = None
    weight_used: float | None = None
    storage_location: str | None = None
    archived_at: str | None = None


class Spools(RootModel[list[Spool]]):
    pass


class File(BaseModel):
    id: int
    filename: str
    print_name: str | None = None
    file_type: str | None = None
    print_time_seconds: int | None = None
    filament_used_grams: float | None = None
    sliced_for_model: str | None = None
    print_count: int = 0
    created_at: str = ""


class Files(RootModel[list[File]]):
    pass


class Filament(BaseModel):
    slot_id: int
    type: str | None = None
    color: str | None = None
    used_grams: float | None = None
    used_in_plate: bool | None = None


class Requirements(BaseModel):
    filename: str = ""
    filaments: list[Filament] = []


class QueueItem(BaseModel):
    id: int
    position: int | None = None
    created_at: datetime | None = None


class QueueEntry(BaseModel):
    id: int
    status: Literal["pending", "printing", "completed", "failed", "skipped", "cancelled"]
    created_at: datetime
    completed_at: datetime | None = None
    printer_id: int | None = None
    printer_name: str | None = None
    archive_id: int | None = None
    archive_name: str | None = None
    library_file_name: str | None = None


class Message(BaseModel):
    message: str = ""


class Archive(BaseModel):
    id: int
    print_name: str | None = None
    filename: str = ""
    timelapse_path: str | None = None
    status: str = ""
    completed_at: datetime | None = None


class Archives(RootModel[list[Archive]]):
    pass


class StreamToken(BaseModel):
    token: str


class Thumbnails(BaseModel):
    thumbnails: list[str]


class Upload(BaseModel):
    id: int
    duplicate_of: int | None = None


M = TypeVar("M", bound=BaseModel)


class SlicerSettings(BaseModel):
    """The one field of `AppSettings` she reads: whether the household's Bambuddy slices through its slicer sidecar."""

    use_slicer_api: bool


class PresetRef(BaseModel):
    source: str
    id: str


class SpoolPreset(BaseModel):
    preset_id: str
    preset_name: str
    preset_source: str
    tray_info_idx: str | None = None


class LoadedTray(BaseModel):
    tray_id: int
    tray_type: str | None = None
    tray_sub_brands: str | None = None
    tray_color: str | None = None
    tray_info_idx: str | None = None
    exists: bool | None = None
    saved_preset: SpoolPreset | None = None


class LoadedUnit(BaseModel):
    id: int
    trays: list[LoadedTray]


class Nozzle(BaseModel):
    extruder_id: int
    diameter: str | None = None


class LoadedPrinter(BaseModel):
    id: int
    model: str | None = None
    ams: list[LoadedUnit] = []
    nozzles: list[Nozzle] = []


class LoadedSpools(BaseModel):
    """`LoadedSpoolsResponse`, which lists only the printers Bambuddy is connected to."""

    printers: list[LoadedPrinter]


class Profile(BaseModel):
    id: str
    name: str
    filament_type: str | None = None
    compatible_printers: list[str] | None = None


class Tier(BaseModel):
    printer: list[Profile] = []
    process: list[Profile] = []
    filament: list[Profile] = []


class Presets(BaseModel):
    local: Tier = Tier()
    orca_cloud: Tier = Tier()
    cloud: Tier = Tier()
    standard: Tier
    stock_aliases: dict[str, PresetRef] = {}


class PrinterModels(RootModel[dict[str, str]]):
    pass


class Plates(BaseModel):
    embedded_process: str | None = None


class SliceStarted(BaseModel):
    job_id: int


class SliceResult(BaseModel):
    library_file_id: int
    print_time_seconds: int | None = None
    filament_used_g: float | None = None


class SliceJob(BaseModel):
    status: Literal["pending", "running", "completed", "failed"]
    source_id: int
    result: SliceResult | None = None
    error_status: int | None = None


def parsed(model: type[M], body: object) -> M:
    """Raises BambuddyFailed(`not_bambuddy`) when `body` is not that shape."""
    try:
        return model.model_validate(body)
    except ValidationError as e:
        raise BambuddyFailed("not_bambuddy") from e
