"""A library file sliced, through the Printing service (`ashley.printing.printing`), as her `printing_slice` tool
(`printing_queue_specs`). Offered beside `printing_queue`, only where the reply reaches the speaker alone. She names the
printer and the AMS slot feeding each filament; the manager's adapter finds the settings, and the answer says which it
used. A call waits up to `slice_wait_s` (`printing.json`) for the slice and then answers that it is still going, with the
`job_id` that reads it. Outcomes: `sliced`, `slicing`, the reasons of `printing.model.Sliced`, `unreachable`,
`not_bambuddy`, `unavailable`. Arguments and results are never logged; `tools.call` carries the tool, outcome and how
many files were made."""

import asyncio
import time
from dataclasses import replace

from .. import services
from ..inference.model import ToolCall, ToolResult
from ..printing.model import NotConnected, PrintingFailed, PrintingUnavailable, Reason, Sliced, Slicing
from ..printing.printing import Printing
from . import bench_results, printing_render
from .printing_config import PrintingConfig
from .printing_queue_specs import SLICE, SLICE_INSTRUCTIONS, SliceCall, slice_call, slice_spec
from .tools import Catalogue, Tools, ToolsUnavailable

_OUTCOMES: dict[Sliced, str] = {
    "not_set_up": ("Bambuddy has no slicer set up, so nothing here can slice: the person slices the model in their "
                   "slicer. To have it done here, someone in the household runs Bambuddy's slicer sidecar and turns on "
                   "the slicer API in Bambuddy's settings"),
    "not_found": "the file is not in Bambuddy; printing_files lists the files",
    "no_printer": ("Bambuddy has no connected printer with that id; a printer that is off cannot say what is loaded. "
                   "printing_printers lists them"),
    "no_such_filament": "the file has no filament of that number; printing_needs lists them",
    "missing_slots": "say which AMS slot feeds these filaments too; printing_ams lists what the slots hold",
    "no_such_slot": "the printer has no such AMS slot; printing_ams lists them",
    "empty_slot": "that AMS slot is empty; pick a loaded one, or ask the person to load it",
    "no_printer_profile": ("the slicer has no settings for that printer's model and nozzle; the person slices it in "
                           "their slicer"),
    "no_process_profile": "the slicer has no process settings for that printer's nozzle",
    "unknown_process": "no process settings of that name for this printer; use one of these names, or leave it out",
    "no_filament_profile": ("the slicer has no settings for that slot's material on this printer; pick another slot, or "
                            "someone sets the slot's filament profile in Bambuddy"),
    "rejected": ("Bambuddy could not slice it with those settings: it takes an STL or an unsliced 3MF, the model must "
                 "fit the printer, and the build plate must suit the filament. Try another build_plate, or the person "
                 "opens it in their slicer to see why"),
    "refused": ("the household's key may not use a saved Bambu Cloud profile: someone allows the key cloud access in "
                "Bambuddy"),
    "timed_out": "the slicer ran out of time; the person can slice it in their slicer",
    "failed": "the slicer failed or did not answer; someone checks Bambuddy's slicer sidecar, then ask again",
    "gone": ("Bambuddy no longer has that slice job; look in printing_files for the sliced file before slicing "
             "again")}


def _why(done: Slicing) -> str:
    about = f" (filament {', '.join(str(n) for n in done.needs)})" if done.needs else ""
    names = f": {'; '.join(done.processes)}" if done.processes else ""
    return f"{_OUTCOMES[done.state]}{about}{names}"


_FAILED: dict[Reason, tuple[str, str]] = {
    "refused": ("refused", "Bambuddy turned the household's key away; it needs to read status and manage the library, "
                           "and someone in the household can replace it in settings"),
    "unreachable": ("unreachable", "Bambuddy did not answer; look in printing_files before slicing again"),
    "unrecognised": ("not_bambuddy", "Bambuddy answered with something unexpected")}


class PrintSliceTools(Tools):
    def __init__(self, household_id: int, config: PrintingConfig) -> None:
        self._household_id = household_id
        self._config = config
        self._connected: bool | None = None

    async def catalogue(self) -> Catalogue:
        """No tools when the household has no printing manager. Raises ToolsUnavailable when its link cannot be read."""
        if not await self._is_connected():
            return Catalogue((), None)
        return Catalogue((slice_spec(self._config),), SLICE_INSTRUCTIONS)

    async def call(self, call: ToolCall) -> ToolResult:
        """Never raises: an unknown tool, bad arguments, no manager, or the manager failing are each an error result."""
        started = time.monotonic()
        if call.name != SLICE:
            return bench_results.failed(call, started, "unknown_tool", f"no tool named {call.name}")
        asked = slice_call(dict(call.arguments), self._config)
        if isinstance(asked, str):
            return bench_results.failed(call, started, "bad_arguments", asked)
        try:
            if not await self._is_connected():
                raise NotConnected
            return await self._slice(call, started, asked)
        except (ToolsUnavailable, PrintingUnavailable):
            return bench_results.failed(call, started, "unavailable", "the household's connections cannot be read")
        except NotConnected:
            return bench_results.failed(call, started, "not_connected", "the household has not connected Bambuddy")
        except PrintingFailed as e:
            outcome, hint = _FAILED[e.reason]
            return bench_results.failed(call, started, outcome, hint)

    async def _slice(self, call: ToolCall, started: float, asked: SliceCall) -> ToolResult:
        printing, household = services.get(Printing), self._household_id
        if asked.request is None:
            assert asked.job_id is not None
            done = await self._waited(await printing.slice_job(household, asked.job_id, asked.file_id), asked.file_id)
            return self._answer(call, started, done, asked.file_id, began=False)
        begun = await printing.slice(household, asked.request)
        done = replace(await self._waited(begun, asked.file_id), used=begun.used)
        return self._answer(call, started, done, asked.file_id, began=begun.state == "slicing")

    async def _waited(self, done: Slicing, file_id: str) -> Slicing:
        deadline = time.monotonic() + self._config.slice_wait_s
        while done.state == "slicing" and done.job_id is not None and time.monotonic() < deadline:
            await asyncio.sleep(self._config.slice_poll_s)
            done = await services.get(Printing).slice_job(self._household_id, done.job_id, file_id)
        return done

    def _answer(self, call: ToolCall, started: float, done: Slicing, source: str, *, began: bool) -> ToolResult:
        if done.state not in ("slicing", "sliced"):
            return bench_results.failed(call, started, done.state, _why(done))
        got = bench_results.ok(call, started, printing_render.sliced(done, source), rows=int(done.state == "sliced"))
        return replace(got, changed=began)

    async def _is_connected(self) -> bool:
        if self._connected is None:
            try:
                self._connected = await services.get(Printing).connected(self._household_id)
            except PrintingUnavailable as e:
                raise ToolsUnavailable("printing unavailable") from e
        return self._connected
