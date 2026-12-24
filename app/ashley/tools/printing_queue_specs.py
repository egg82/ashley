"""The print-queue, cancel and upload tools as the model sees them, and their arguments checked. `printing_queue` puts a
staged print in the household's queue at tier `asks_if_tainted`: a turn that has read outside words holds it for the
person's OK without a judge, any other turn queues it, and a turn nobody asked for goes by the person's "what she may
just do" setting (`trust/kinds.json`, `printing`). What it queued carries its Undo, `printing_cancel` of the entry.
`printing_cancel` takes a waiting print out of the queue and is `judged`. `printing_upload` adds a file to the
household's print library and is `judged`: it starts nothing and a library file is deleted in Bambuddy. `printing_slice`
writes a sliced file into the library and is `judged` for the same reason. None returns text written outside the
household."""

import re
from dataclasses import dataclass
from typing import Any, get_args

from ..inference.model import ToolSpec
from ..printing.model import BuildPlate, Placement, QueueRequest, SliceRequest
from .printing_config import PrintingConfig

QUEUE = "printing_queue"
CANCEL = "printing_cancel"
UPLOAD = "printing_upload"
SLICE = "printing_slice"

_ID = re.compile(r"^[0-9]{1,12}$")
_PROCESS_CHARS = 200
BUILD_PLATES: tuple[BuildPlate, ...] = get_args(BuildPlate)
MODEL_SUFFIXES = (".stl", ".3mf")
"""What a bench file may be to go to the library: the two kinds of printable model a bench holds."""

QUEUE_INSTRUCTIONS = ("printing_queue puts a library file in a printer's queue, by the ids printing_files and "
                      "printing_printers give. It is never started by you: it waits in Bambuddy, staged, until a person "
                      "starts it at the printer, and only a file that is sliced for the printer can be queued. Say which "
                      "AMS slot should feed each of the file's filaments (from printing_needs and printing_ams) in "
                      "slots; a filament with no slot is left for Bambuddy to choose. Say what you queued and where; "
                      "when the answer says it is held for the person's OK, say it waits on them instead. "
                      "printing_cancel takes a queued print out of the queue by the item_id printing_queue gave, while "
                      "nobody has started it. When a person wants a queued print shown on a bench, or you sent it from "
                      "that bench, it goes up as a print piece (bench_add, kind print, body "
                      '{"print": "<item_id>", "queued_at": "<queued_at>"}, both as printing_queue answered).')
UPLOAD_INSTRUCTIONS = ("printing_upload puts a bench's STL or 3MF file piece in the print library, and answers with the "
                       "library file's id, which printing_queue takes. Bambuddy queues only a sliced file, so an STL or "
                       "an unsliced 3MF is sliced first: with printing_slice when you have it, else (or when it answers "
                       "not_set_up) by the person in their slicer.")
SLICE_INSTRUCTIONS = ("printing_slice slices a library STL or 3MF in Bambuddy for one printer, with the filament in the "
                      "AMS slots you name, and answers with the print time, the filament needed and the sliced file's id, "
                      "which printing_queue takes. It moves no printer. Pick the slot holding the filament the person "
                      "wants (printing_ams), and give printing_queue the same slots afterwards. An STL has one filament, "
                      "need 1; a 3MF's are listed by printing_needs. The settings are found from the printer, its nozzle "
                      "and what the slot holds; say which filament profile was used, and say so when it was only the "
                      "generic one for the material (chosen_by generic). Leave process out unless the person wants "
                      "another layer height; a wrong name answers with the names there are. The model is sliced for the "
                      "build plate the answer names, so say which, and give build_plate when the printer has another "
                      "one on. When it answers slicing, say it is still going; call again with the same file_id and the "
                      "job_id to read it, and do not start it again. A time or filament answered as unknown is unknown, "
                      "not zero.")


def _slots_schema(config: PrintingConfig, description: str) -> dict[str, object]:
    return {"type": "array", "maxItems": config.placements_max, "items": {
        "type": "object", "properties": {
            "need": {"type": "integer", "minimum": 1, "description": "the file's filament, by the slot printing_needs gives"},
            "unit": {"type": "integer", "minimum": 1, "description": "the AMS unit, as printing_ams gives it"},
            "slot": {"type": "integer", "minimum": 1, "description": "the slot of that unit"}},
        "required": ["need", "unit", "slot"]}, "description": description}


def queue_spec(config: PrintingConfig) -> ToolSpec:
    slots = _slots_schema(config, "which AMS slot feeds each filament you have an opinion on")
    queue = {"type": "object", "properties": {
        "file_id": {"type": "string", "description": "the library file, by the id printing_files gives"},
        "printer_id": {"type": "string", "description": "the printer, by the id printing_printers gives"},
        "slots": slots,
        "plate": {"type": "integer", "minimum": 1, "description": "the plate of a multi-plate file; omit for Bambuddy's choice"}},
             "required": ["file_id", "printer_id"]}
    return ToolSpec(QUEUE, "Put a library file in a printer's queue, staged: a person starts it from Bambuddy.", queue,
                    reads=False, outside=False, tier="asks_if_tainted", label="Queued a print in Bambuddy")


def cancel_spec() -> ToolSpec:
    cancel = {"type": "object", "properties": {
        "item_id": {"type": "string", "description": "the queued print, by the item_id printing_queue gave"}},
              "required": ["item_id"]}
    return ToolSpec(CANCEL, "Take a print that is waiting in the queue out of it, before anyone starts it.", cancel,
                    reads=False, outside=False, tier="judged", label="Cancelled a queued print")


def upload_spec() -> ToolSpec:
    upload = {"type": "object", "properties": {
        "piece": {"type": "integer", "description": "the bench's STL or 3MF file piece, by its id"}}, "required": ["piece"]}
    return ToolSpec(UPLOAD, "Add this bench's STL or 3MF file piece to the print library, so it can be queued; its "
                    "library id is the answer.", upload, reads=False, outside=False, tier="judged",
                    label="Added a file to the print library")


def slice_spec(config: PrintingConfig) -> ToolSpec:
    wanted = {"type": "object", "properties": {
        "file_id": {"type": "string", "description": "the library file to slice, by the id printing_files gives"},
        "printer_id": {"type": "string", "description": "the printer, by the id printing_printers gives"},
        "slots": _slots_schema(config, "which AMS slot feeds each filament the file prints with"),
        "process": {"type": "string", "description": "the process profile's exact name; omit for the default"},
        "build_plate": {"type": "string", "enum": list(BUILD_PLATES),
                        "description": "the build plate on the printer; omit for Textured PEI Plate"},
        "plate": {"type": "integer", "minimum": 1, "description": "the plate of a multi-plate file; omit for the first"},
        "job_id": {"type": "string", "description": "a slice still going, to read it instead of starting one"}},
              "required": ["file_id"]}
    return ToolSpec(SLICE, "Slice a library file for a printer and the filament in its AMS slots, or read a slice still "
                    "going: print time, filament needed and the sliced file.", wanted, reads=False, outside=False,
                    tier="judged", label="Sliced a model in Bambuddy")


@dataclass(frozen=True)
class SliceCall:
    file_id: str
    job_id: str | None
    request: SliceRequest | None
    """The slice to start, None when a job is to be read."""


def slice_call(arguments: dict[str, object], config: PrintingConfig) -> SliceCall | str:
    """`printing_slice`'s arguments checked, or the reason they are wrong, which names no value."""
    file, job = arguments.get("file_id"), arguments.get("job_id")
    if not isinstance(file, str) or not _ID.match(file):
        return "file_id is an id as printing_files gives it"
    if job is not None:
        if not isinstance(job, str) or not _ID.match(job):
            return "job_id is an id as printing_slice gives it"
        return SliceCall(file, job, None)
    printer, process, bed = (arguments.get(k) for k in ("printer_id", "process", "build_plate"))
    if not isinstance(printer, str) or not _ID.match(printer):
        return "printer_id is an id as printing_printers gives it"
    if process is not None and (not isinstance(process, str) or not 0 < len(process) <= _PROCESS_CHARS):
        return "process is a process profile's name"
    if bed is not None and bed not in BUILD_PLATES:
        return f"build_plate is one of: {', '.join(BUILD_PLATES)}"
    plate = _positive(arguments.get("plate"))
    if arguments.get("plate") is not None and plate is None:
        return "plate is a whole number from 1"
    placements = _placements(arguments.get("slots"), config)
    if isinstance(placements, str):
        return placements
    return SliceCall(file, None, SliceRequest(file, printer, placements, process, bed, plate))


def queue_request(arguments: dict[str, object], config: PrintingConfig) -> QueueRequest | str:
    """The print `printing_queue`'s arguments ask for, or the reason they are wrong, which names no value."""
    file, printer = arguments.get("file_id"), arguments.get("printer_id")
    if not isinstance(file, str) or not _ID.match(file):
        return "file_id is an id as printing_files gives it"
    if not isinstance(printer, str) or not _ID.match(printer):
        return "printer_id is an id as printing_printers gives it"
    plate = _positive(arguments.get("plate"))
    if arguments.get("plate") is not None and plate is None:
        return "plate is a whole number from 1"
    placements = _placements(arguments.get("slots"), config)
    if isinstance(placements, str):
        return placements
    return QueueRequest(file, printer, placements, plate)


def _placements(given: object, config: PrintingConfig) -> tuple[Placement, ...] | str:
    if given is None:
        return ()
    wrong = f"slots is a list of at most {config.placements_max} of need, unit and slot, each a whole number from 1"
    loose: Any = given
    if not isinstance(given, list):
        return wrong
    entries = list[object](loose)
    if len(entries) > config.placements_max:
        return wrong
    found: list[Placement] = []
    for entry in entries:
        loose_entry: Any = entry
        if not isinstance(entry, dict):
            return wrong
        fields = dict[object, object](loose_entry)
        need, unit, slot = _positive(fields.get("need")), _positive(fields.get("unit")), _positive(fields.get("slot"))
        if need is None or unit is None or slot is None:
            return wrong
        if any(p.need == need for p in found):
            return "each filament is named once in slots"
        found.append(Placement(need, unit, slot))
    return tuple(found)


def _positive(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 1 else None


def cancel_item(arguments: dict[str, object]) -> str | None:
    """The queue entry `printing_cancel` names, None when the argument is not an id as `printing_queue` gives it."""
    item = arguments.get("item_id")
    return item if isinstance(item, str) and _ID.match(item) else None


def upload_piece(arguments: dict[str, object]) -> int | str:
    """The bench piece `printing_upload` names, or the reason the argument is wrong."""
    return _positive(arguments.get("piece")) or "piece is a whole number, a piece's id"
