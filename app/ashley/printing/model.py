"""The household's 3D printing as she sees it, whichever manager runs the printers: plain records whose fields are stated
in printing terms. An adapter (for Bambuddy, `ashley.bambuddy.printing`) fills them from its backend's own shapes; nothing
outside it knows those shapes."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

Reason = Literal["refused", "unreachable", "unrecognised"]
"""Why a read failed: `refused`, the backend turned the household's key away (or the key lacks a permission the read
needs); `unreachable`, no answer in time or a server error; `unrecognised`, what answered is not that backend's API."""


@dataclass(frozen=True)
class Slot:
    """One filament slot of an AMS unit: `slot` counts from 1, `material` is the filament type the slot holds ("PLA"),
    `colour` its hex colour ("#RRGGBB"), `remaining_percent` how much of the spool is left (None when the printer does
    not know), and `spool_id` the stock spool the household says is loaded (`ashley.stock.model.Spool.id`; None when none
    is recorded for the slot). An empty slot has no material, colour or remaining amount."""

    slot: int
    material: str | None
    colour: str | None
    remaining_percent: int | None
    spool_id: str | None
    empty: bool


@dataclass(frozen=True)
class AmsUnit:
    """One AMS unit of a printer: `unit` counts from 1, `humidity` is the unit's relative humidity in percent as the backend
    passes it on, and None when it reports none."""

    unit: int
    humidity: int | None
    slots: tuple[Slot, ...]


@dataclass(frozen=True)
class Fault:
    """A problem a printer reports: its `code` and the backend's `text` for it when it has one."""

    code: str
    text: str | None


@dataclass(frozen=True)
class Printer:
    """A printer the household has. `id` is the backend's, `name` what the household calls it, `online` whether the
    backend can reach it. `state` is the backend's word for what it is doing (`RUNNING`, `IDLE`, `PAUSE`, `FINISH`,
    `FAILED`, as the printer says them), None when it says nothing. `job` is the name of the print it is on, `percent` how
    far along that print is (0 to 100), `minutes_left` the time it expects to need, `layer` and `layers` where it is in it;
    each None when there is no print or the printer does not say. `faults` are the problems it reports now, `ams` its
    AMS units, empty for a printer with none. `run` is the backend's reference for the print it is on, the one
    `PrintJob.run` holds for the queue entry that started it; None when the backend does not say."""

    id: str
    name: str
    model: str | None
    online: bool
    state: str | None
    job: str | None
    percent: float | None
    minutes_left: int | None
    layer: int | None
    layers: int | None
    faults: tuple[Fault, ...]
    ams: tuple[AmsUnit, ...]
    run: str | None = None


@dataclass(frozen=True)
class PrintFile:
    """A file in the household's print library: `id` as `Printing.needs` takes it, `name` the model's name (or the file's),
    `kind` the file's type (`3mf`, `gcode`), `print_seconds` how long its slice takes to print, `grams` the filament it
    uses in all, `printer_model` the printer it was sliced for, `prints` how many times it has been printed. A field the
    backend leaves out is None."""

    id: str
    name: str
    kind: str | None
    print_seconds: int | None
    grams: float | None
    printer_model: str | None
    prints: int


@dataclass(frozen=True)
class Need:
    """One filament a file needs: the `slot` of the project (from 1), the `material` and hex `colour` it is sliced with,
    and the `grams` it uses; each None when the file does not say."""

    slot: int
    material: str | None
    colour: str | None
    grams: float | None


@dataclass(frozen=True)
class Placement:
    """Where one filament of a file is to come from: the file's filament `need` (`Need.slot`, from 1) is fed from AMS
    `unit` (`AmsUnit.unit`, from 1), `slot` (`Slot.slot`, from 1) of the printer it is queued on."""

    need: int
    unit: int
    slot: int


@dataclass(frozen=True)
class QueueRequest:
    """A print to queue: library file `file_id` on printer `printer_id`, its filaments fed as `placements` say (a need
    with no placement is left to the manager), `plate` the plate of a multi-plate file to print (from 1; None for the
    manager's choice). It is always staged: it waits in the queue until a person starts it."""

    file_id: str
    printer_id: str
    placements: tuple[Placement, ...] = ()
    plate: int | None = None


Queued = Literal["queued", "not_found", "rejected"]
"""What became of a queued print: `queued`; `not_found`, the file or the printer is not the household's; `rejected`, the
manager would not queue it (a file that is not sliced, a filament the printer cannot supply, a placement it does not
accept)."""


@dataclass(frozen=True)
class Queueing:
    """What `Printing.queue` did: the outcome, and the queue entry's `item_id`, `position` (from 1, None when the
    manager does not say) and `queued_at`, when it was made (None when the manager does not say), when it is `queued`."""

    outcome: Queued
    item_id: str | None = None
    position: int | None = None
    queued_at: datetime | None = None


JobState = Literal["queued", "printing", "finished", "failed", "cancelled", "skipped"]
"""Where a queue entry stands: `queued`, waiting to be started; `printing`; `finished`, printed; `failed`; `cancelled`,
taken out or stopped by a person; `skipped`, the manager passed over it."""


@dataclass(frozen=True)
class PrintJob:
    """One entry of the print queue, kept after its print ends until a person removes it. `id` with `queued_at` names it
    for good: a manager may give a removed entry's id out again. `name` is the file's, `printer_id` and `printer_name`
    the printer it is for (None for an entry given to no printer yet), `run` the reference `Printer.run` holds while this
    entry is what the printer prints (None until it has started), `ended_at` when it ended."""

    id: str
    queued_at: datetime
    state: JobState
    name: str | None
    printer_id: str | None
    printer_name: str | None
    run: str | None
    ended_at: datetime | None


Cancelled = Literal["cancelled", "gone"]
"""What became of a cancel of a queued print: `cancelled`, it left the queue without printing; `gone`, the manager has no
such entry waiting (it was started, finished, cancelled already, or removed), so nothing was changed."""


Uploaded = Literal["uploaded", "rejected"]
"""What became of an uploaded file: `uploaded`, now in the library (`already_there` when the library already held the same
file, and `file_id` is that one); `rejected`, the manager would not take it (a type or size it does not accept)."""


@dataclass(frozen=True)
class Uploading:
    """What `Printing.upload` did: the outcome and the library file's `file_id` as `Printing.files` gives it."""

    outcome: Uploaded
    file_id: str | None = None
    already_there: bool = False


BuildPlate = Literal["Cool Plate", "Engineering Plate", "High Temp Plate", "Textured PEI Plate", "Supertack Plate"]
"""The build plates a model can be sliced for. The plate on the printer has to be the one it was sliced for."""


@dataclass(frozen=True)
class SliceRequest:
    """A slice to run: library file `file_id` for printer `printer_id`, its filaments fed as `placements` say (every one
    the plate prints with needs a placement). `process` is the name of the layer-height settings, None for the manager's
    default; `build_plate` None for the adapter's default; `plate` the plate of a multi-plate file (from 1; None for the
    first)."""

    file_id: str
    printer_id: str
    placements: tuple[Placement, ...] = ()
    process: str | None = None
    build_plate: BuildPlate | None = None
    plate: int | None = None


ProfileFound = Literal["saved_profile", "name", "generic"]
"""How a slot's filament settings were found: `saved_profile`, the ones the manager keeps for that slot; `name`, by the
name of those or of the spool's brand; `generic`, the generic ones for the slot's material."""


@dataclass(frozen=True)
class FedProfile:
    """One filament of a slice: the file's filament `need`, the AMS `unit` and `slot` it is fed from, and the name of the
    settings used for it."""

    need: int
    unit: int
    slot: int
    profile: str
    found: ProfileFound


@dataclass(frozen=True)
class SliceProfiles:
    """What a slice was made with: the names of the printer's and the process's settings, the build plate, and each placed
    filament."""

    printer: str
    process: str
    build_plate: str
    filaments: tuple[FedProfile, ...]


Sliced = Literal["slicing", "sliced", "not_set_up", "not_found", "no_printer", "no_such_filament", "missing_slots",
                 "no_such_slot", "empty_slot", "no_printer_profile", "no_process_profile", "unknown_process",
                 "no_filament_profile", "rejected", "refused", "timed_out", "failed", "gone"]
"""Where a slice stands: `slicing`, not finished; `sliced`. Not started: `not_set_up`, the manager has no slicer;
`not_found`, no such file; `no_printer`, no such printer is connected; `no_such_filament`, the file has no filament of
that number; `missing_slots`, a filament the plate prints with has no placement; `no_such_slot`, `empty_slot`, a placement
names a slot the printer lacks or that holds nothing; `no_printer_profile`, `no_process_profile`, `no_filament_profile`,
the slicer has no settings for that printer, nozzle or slot's material; `unknown_process`, the named one is not one of the
printer's. Ended: `rejected`, the model or the settings cannot be sliced; `refused`, the key may not use the settings;
`timed_out`, the manager stopped waiting for the slicer; `failed`, the slicer failed or did not answer; `gone`, the
manager no longer has the job."""


@dataclass(frozen=True)
class Slicing:
    """What a slice did. `job_id` reads it again while it is `slicing`. When `sliced`, `file_id` is the sliced file in the
    library, `print_seconds` how long it takes to print and `grams` the filament it needs, each None when the manager
    does not say. `used` is what a slice started by this call was made with. `needs` are the file's filaments a refusal is
    about, `processes` the names an `unknown_process` can be chosen from."""

    state: Sliced
    job_id: str | None = None
    file_id: str | None = None
    print_seconds: int | None = None
    grams: float | None = None
    used: SliceProfiles | None = None
    needs: tuple[int, ...] = ()
    processes: tuple[str, ...] = ()


@dataclass(frozen=True)
class Page[T]:
    """What one read holds, and `total`, how many the backend holds in all."""

    rows: tuple[T, ...]
    total: int


class PrintingFailed(Exception):
    def __init__(self, reason: Reason) -> None:
        super().__init__(reason)
        self.reason: Reason = reason


class PrintingUnavailable(Exception):
    """The household's link to its printing manager cannot be read."""


class NotConnected(Exception):
    """The household has no printing manager."""
