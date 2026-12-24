"""A fake Bambuddy behind `httpx2.MockTransport`, answering the routes she reads in the shapes its OpenAPI document
(v1.3.1) gives them: `PrinterResponse`, `PrinterStatus` with `AMSUnit`/`AMSTray`/`HMSErrorResponse`, `FileListResponse`,
`SpoolmanSlotAssignmentEnriched`, and, where the document gives no schema (the spoolman inventory spools, a file's filament
requirements), the shape its descriptions name. No live response was captured. Printer names, serials and hosts are made up.
Every request is recorded with its path, query and `X-API-Key` header; one without the key is 401.

The writes follow the document too: `POST /api/v1/queue/` takes `PrintQueueItemCreate` (a body naming a field the
schema lacks, or a field of the wrong type, is 422) and answers a `PrintQueueItemResponse`; `POST /api/v1/library/files`
takes the multipart `file` of `Body_upload_file_api_v1_library_files_post` and answers a `FileUploadResponse`, `duplicate_of`
naming the earlier file when the same bytes came before. The document does not say which files the queue turns away, nor
which types an upload does; the fake turns away a file in `unsliced` (422) and an upload whose name ends `.exe` (415).
`POST /api/v1/queue/:id/cancel` is as Bambuddy's source (`backend/app/api/routes/print_queue.py`, `cancel_queue_item`)
gives it, read 2026-11-27: 404 for an entry it does not have, 400 unless the entry is `pending`, else the entry becomes
`cancelled` and it answers `{"message"}`. `states` holds each queued entry's status by id and `entries` the rest of
it; `GET /api/v1/queue/:id` answers both as a `PrintQueueItemResponse`, 404 for an entry it does not have.

The camera routes are as its source (`backend/app/api/routes/camera.py`, `archives.py`) and a live read of v1.3.1 give them, with
Bambuddy's login on: `POST /api/v1/printers/camera/stream-token` answers `{"token"}`, and
`GET /api/v1/printers/:id/camera/snapshot?token=` answers a JPEG, 401 without a token it minted and 503 for a printer in
`dark`; `GET /api/v1/archives/?printer_id=` lists that printer's archives (`ArchiveResponse` fields), those with a
`timelapse_path` holding one; `GET /api/v1/archives/:id/timelapse/thumbnails?count=&width=` answers `{"thumbnails": [base64
JPEG...], "timestamps": [...]}` for an archive of a timelapse. Every picture, title and path is made up."""

import base64
import json
import re
from dataclasses import dataclass, field

import httpx2
from ashley.bambuddy.client import HttpBambuddy
from ashley.connections.model import Kind
from money_support import HeldConnections

BASE = "https://prints.test"
KEY = "the-households-print-key"
KIND: Kind = "bambuddy"


def tray(id_: int, type_: str | None, color: str | None, remain: int, exists: bool = True) -> dict[str, object]:
    return {"id": id_, "tray_color": color, "tray_type": type_, "tray_sub_brands": "Sub " + str(type_), "remain": remain,
            "exists": exists, "state": 11}


def status(id_: int = 1, name: str = "Shed X1C", state: str = "RUNNING", name_of_print: str | None = "Benchy",
           humidity: int | None = 3) -> dict[str, object]:
    return {"id": id_, "name": name, "connected": True, "state": state, "current_print": name_of_print,
            "subtask_name": name_of_print, "progress": 42.0, "remaining_time": 95, "layer_num": 80, "total_layers": 190,
            "hms_errors": [{"code": "0300_0100", "attr": 1, "module": 3, "severity": 2, "actions": [],
                            "full_code": "0300_0100_0002_0001", "description": "Heatbed temperature abnormal"}],
            "ams": [{"id": 0, "humidity": humidity, "temp": 24.5, "is_ams_ht": False, "tray": [
                tray(0, "PLA", "FF0000FF", 80), tray(1, "PETG", "00FF00FF", -1), tray(2, None, "00000000", 0, False),
                tray(3, "PLA", "ffffff", 55)]}],
            "ams_exists": True, "vt_tray": [], "sdcard": True}


def printer(id_: int = 1, name: str = "Shed X1C") -> dict[str, object]:
    return {"id": id_, "name": name, "serial_number": "00M00A000000000", "ip_address": "192.0.2.10", "model": "X1C",
            "is_active": True, "created_at": "2026-01-01T00:00:00", "updated_at": "2026-01-01T00:00:00"}


def spool(id_: int, material: str = "PLA", used: float = 100.0, archived: str | None = None,
          rgba: str | None = "FF0000FF", location: str | None = "Shelf 2") -> dict[str, object]:
    return {"id": id_, "material": material, "brand": "Acme", "color_name": "Red", "rgba": rgba, "label_weight": 1000,
            "core_weight": 250, "weight_used": used, "storage_location": location, "archived_at": archived,
            "created_at": "2026-01-01T00:00:00", "updated_at": "2026-01-01T00:00:00"}


def library_file(id_: int, name: str, created: str = "2026-11-01T00:00:00") -> dict[str, object]:
    return {"id": id_, "folder_id": None, "filename": name + ".3mf", "file_type": "3mf", "file_size": 1,
            "thumbnail_path": None, "print_count": 2, "created_at": created, "print_name": name,
            "print_time_seconds": 3600, "filament_used_grams": 12.5, "sliced_for_model": "X1C"}


JPEG = b"\xff\xd8\xff\xe0made-up-frame"


def archive(id_: int, printer_id: int, print_name: str | None, timelapse: bool = True) -> dict[str, object]:
    return {"id": id_, "printer_id": printer_id, "filename": f"plate-{id_}.gcode.3mf", "file_path": f"archives/{id_}.3mf",
            "print_name": print_name, "status": "completed", "started_at": "2026-11-01T10:00:00",
            "completed_at": "2026-11-01T12:00:00", "created_at": "2026-11-01T12:01:00",
            "timelapse_path": f"timelapse/{id_}.mp4" if timelapse else None}


QUEUE_FIELDS: dict[str, tuple[type, ...]] = {
    "printer_id": (int, type(None)), "target_model": (str, type(None)), "library_file_id": (int, type(None)),
    "archive_id": (int, type(None)), "manual_start": (bool,), "ams_mapping": (list, type(None)),
    "plate_id": (int, type(None)), "require_previous_success": (bool,), "auto_off_after": (bool,),
    "skip_filament_check": (bool,), "quantity": (int,), "use_ams": (bool,)}
"""The `PrintQueueItemCreate` fields the adapter may send, each with the JSON types the schema gives it."""


def _typed(value: object, types: tuple[type, ...]) -> bool:
    """JSON-typed: a bool is not an integer."""
    return isinstance(value, types) and not (isinstance(value, bool) and bool not in types)


def bodies() -> dict[str, object]:
    return {
        "/api/v1/printers/": [printer()],
        "/api/v1/printers/1/status": status(),
        "/api/v1/spoolman/inventory/slot-assignments/all": [
            {"printer_id": 1, "printer_name": "Shed X1C", "ams_id": 0, "tray_id": 0, "spoolman_spool_id": 7,
             "ams_label": None}],
        "/api/v1/spoolman/inventory/spools": [spool(7, used=250), spool(8, "PETG", used=900),
                                              spool(9, archived="2026-10-01T00:00:00"), spool(10, used=0, rgba=None,
                                                                                              location="")],
        "/api/v1/library/files": [library_file(1, "Benchy", "2026-10-01T00:00:00"), library_file(2, "Phone stand"),
                                  library_file(3, "Benchy Boat Mk2", "2026-11-10T00:00:00")],
        "/api/v1/library/files/2": library_file(2, "Phone stand"),
        "/api/v1/settings/": {"use_slicer_api": True, "preferred_slicer": "bambu_studio", "slice_engine": "sidecar"},
        "/api/v1/slicer/loaded-spools": spools_loaded(*trays()),
        "/api/v1/slicer/presets": presets(),
        "/api/v1/slicer/printer-models": {"Bambu Lab X1 Carbon": "X1C", "Bambu Lab P1P": "P1P"},
        "/api/v1/library/files/2/plates": {"file_id": 2, "filename": "Phone stand.3mf", "plates": [],
                                           "embedded_printer": None, "embedded_process": None},
        "/api/v1/library/files/2/filament-requirements": {
            "file_id": 2, "filename": "Phone stand.3mf", "filaments": [
                {"slot_id": 1, "type": "PLA", "color": "#FF0000", "used_grams": 10.5},
                {"slot_id": 2, "type": "PETG", "color": "00ff00ff", "used_grams": 2.0}]},
    }


def profile(name: str, source: str = "standard", id_: str | None = None, material: str | None = None) -> dict[str, object]:
    """A `UnifiedPreset`; a bundled one is addressed by its name."""
    return {"id": id_ or name, "name": name, "source": source, "filament_type": material, "filament_colour": None,
            "compatible_printers": None, "inherits": None}


def tier(printer: list[object] | None = None, process: list[object] | None = None,
         filament: list[object] | None = None) -> dict[str, object]:
    return {"printer": printer or [], "process": process or [], "filament": filament or []}


def presets() -> dict[str, object]:
    """A `UnifiedPresetsResponse`. Another nozzle's and another printer's profiles come first, so that taking the first
    of a name is wrong. "Acme PLA Silk" is the person's own, in their cloud."""
    standard = tier(
        [profile("Bambu Lab X1 Carbon 0.2 nozzle"), profile("Bambu Lab X1 Carbon 0.4 nozzle")],
        [profile(n) for n in ("0.08mm Extra Fine @BBL X1C", "0.20mm Standard @BBL P1P",
                              "0.20mm Standard @BBL X1C 0.2 nozzle", "0.16mm Optimal @BBL X1C",
                              "0.20mm Standard @BBL X1C", "0.24mm Draft @BBL X1C")],
        [profile(n, material=m) for n, m in (
            ("Generic PLA @BBL X1C 0.2 nozzle", "PLA"), ("Generic PLA @BBL P1P", "PLA"), ("Generic PLA @BBL X1C", "PLA"),
            ("Generic PETG @BBL X1C", "PETG"), ("Bambu PLA Basic @BBL X1C", "PLA"))])
    mine = tier(filament=[profile("Acme PLA Silk @BBL X1C", "cloud", "PFUSacme1", "PLA")])
    return {"local": tier(), "orca_cloud": tier(), "cloud": mine, "standard": standard, "cloud_status": "ok",
            "orca_cloud_status": "not_authenticated", "stock_aliases": {}}


def loaded(tray_id: int, type_: str | None, idx: str | None = None, color: str = "FF0000FF", brand: str | None = None,
           saved: tuple[str, str, str] | None = None) -> dict[str, object]:
    """A `LoadedSpoolTray`; `saved` is the profile Bambuddy keeps for the slot: its source, id and name."""
    return {"ams_id": 0, "tray_id": tray_id, "tray_type": type_, "tray_sub_brands": brand, "tray_color": color,
            "tray_info_idx": idx, "exists": type_ is not None, "state": 11,
            "saved_preset": None if saved is None else {
                "preset_source": saved[0], "preset_id": saved[1], "preset_name": saved[2], "tray_info_idx": idx}}


def spools_loaded(*trays: dict[str, object], nozzle: str | None = "0.4") -> dict[str, object]:
    """A `LoadedSpoolsResponse` of the one X1C with one AMS."""
    return {"printers": [{"id": 1, "name": "Shed X1C", "model": "X1C", "external": [], "external_holders": 1, "rack": [],
                          "nozzles": [{"extruder_id": 0, "diameter": nozzle, "flow": None}],
                          "ams": [{"id": 0, "is_ams_ht": False, "trays": list(trays)}]}]}


def trays() -> list[dict[str, object]]:
    return [loaded(0, "PLA", "Pacme01", saved=("cloud", "PFUSacme1", "Acme PLA Silk")),
            loaded(1, "PETG", "GFG99", "00FF00FF"), loaded(2, None), loaded(3, "PLA", "GFA00", "FFFFFF", "PLA Basic")]


def slice_job(status: str, source: int = 2, **more: object) -> dict[str, object]:
    """The body `GET /slice-jobs/{id}` builds (`slice_jobs.py`)."""
    return {"job_id": 1, "status": status, "kind": "library_file", "source_id": source, "source_name": "stand.stl",
            "created_at": "2026-11-20T00:00:00+00:00", "started_at": None, "completed_at": None, "progress": None,
            **more}


def sliced(seconds: int = 1427, grams: float = 8.94) -> dict[str, object]:
    """A completed job, its `result` a `SliceResponse`."""
    return slice_job("completed", result={
        "library_file_id": 9, "name": "stand.gcode.3mf", "print_time_seconds": seconds, "filament_used_g": grams,
        "filament_used_mm": 2950.69, "used_embedded_settings": False, "external_write_fallback": None,
        "library_file_ids": None})


@dataclass
class FakeBambuddy:
    """`status` answers every request with that status; `raw` with that body instead of JSON. `key` is the one key it
    accepts (401 otherwise). A path in `missing` answers 404, one in `forbidden` 403."""

    key: str = KEY
    status: int = 200
    raw: bytes | None = None
    answers: dict[str, object] = field(default_factory=bodies)
    missing: set[str] = field(default_factory=set[str])
    forbidden: set[str] = field(default_factory=set[str])
    seen: list[tuple[str, dict[str, str], str | None]] = field(default_factory=list[tuple[str, dict[str, str], str | None]])
    queued: list[dict[str, object]] = field(default_factory=list[dict[str, object]])
    uploaded: list[tuple[str, bytes]] = field(default_factory=list[tuple[str, bytes]])
    unsliced: set[int] = field(default_factory=set[int])
    states: dict[int, str] = field(default_factory=dict[int, str])
    entries: dict[int, dict[str, object]] = field(default_factory=dict[int, dict[str, object]])
    archives: list[dict[str, object]] = field(default_factory=list[dict[str, object]])
    frames: dict[int, list[bytes]] = field(default_factory=dict[int, list[bytes]])
    dark: set[int] = field(default_factory=set[int])
    minted: set[str] = field(default_factory=set[str])
    refused_types: tuple[str, ...] = (".exe",)
    slices: list[tuple[int, dict[str, object]]] = field(default_factory=list[tuple[int, dict[str, object]]])
    jobs: list[dict[str, object]] = field(default_factory=lambda: [sliced()])
    """What the slice job answers, one per read; the last repeats. Empty: Bambuddy has no such job."""
    unsliceable: set[int] = field(default_factory=set[int])

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.seen.append((request.url.raw_path.split(b"?")[0].decode(), dict(request.url.params), request.headers.get("x-api-key")))
        if self.status != 200:
            return httpx2.Response(self.status, headers={"location": "https://elsewhere.test/"})
        if request.headers.get("x-api-key") != self.key:
            return httpx2.Response(401, json={"detail": "Not authenticated"})
        if self.raw is not None:
            return httpx2.Response(200, content=self.raw, headers={"content-type": "text/html"})
        path = request.url.raw_path.split(b"?")[0].decode()
        if path in self.forbidden:
            return httpx2.Response(403, json={"detail": "missing permission"})
        if request.method == "POST":
            return self.write(path, request)
        taken = self.camera(path, request)
        if taken is not None:
            return taken
        if path == "/api/v1/slice-jobs/1" and self.jobs:
            return httpx2.Response(200, json=self.jobs.pop(0) if len(self.jobs) > 1 else self.jobs[0])
        entry = re.fullmatch(r"/api/v1/queue/(\d+)", path)
        if entry is not None and int(entry.group(1)) in self.states:
            number = int(entry.group(1))
            return httpx2.Response(200, json={**self.entries[number], "id": number, "status": self.states[number]})
        body = self.answers.get(path)
        if body is None or path in self.missing:
            return httpx2.Response(404, json={"detail": "Not Found"})
        return httpx2.Response(200, content=json.dumps(body).encode(), headers={"content-type": "application/json"})

    def camera(self, path: str, request: httpx2.Request) -> httpx2.Response | None:
        snapshot = re.fullmatch(r"/api/v1/printers/(\d+)/camera/snapshot", path)
        if snapshot is not None:
            if request.url.params.get("token") not in self.minted:
                return httpx2.Response(401, json={"detail": "Valid camera stream token required."})
            if int(snapshot.group(1)) in self.dark:
                return httpx2.Response(503, json={"detail": "Failed to capture camera frame."})
            return httpx2.Response(200, content=JPEG, headers={"content-type": "image/jpeg"})
        if path == "/api/v1/archives/":
            wanted = int(request.url.params["printer_id"])
            return httpx2.Response(200, json=[a for a in self.archives if a["printer_id"] == wanted])
        thumbs = re.fullmatch(r"/api/v1/archives/(\d+)/timelapse/thumbnails", path)
        if thumbs is not None:
            held = self.frames.get(int(thumbs.group(1)))
            if held is None:
                return httpx2.Response(404, json={"detail": "Timelapse not found"})
            return httpx2.Response(200, json={"thumbnails": [base64.b64encode(f).decode() for f in held],
                                              "timestamps": [float(i) for i in range(len(held))]})
        return None

    def write(self, path: str, request: httpx2.Request) -> httpx2.Response:
        if path == "/api/v1/printers/camera/stream-token":
            self.minted.add(f"token-{len(self.minted)}")
            return httpx2.Response(200, json={"token": f"token-{len(self.minted) - 1}"})
        if path == "/api/v1/queue/":
            return self.enqueue(request)
        if path == "/api/v1/library/files":
            return self.add_file(request)
        asked = re.fullmatch(r"/api/v1/library/files/(\d+)/slice", path)
        if asked is not None:
            return self.start_slice(int(asked.group(1)), request)
        cancel = re.fullmatch(r"/api/v1/queue/(\d+)/cancel", path)
        if cancel is not None:
            return self.cancel(int(cancel.group(1)))
        return httpx2.Response(404, json={"detail": "Not Found"})

    def start_slice(self, file: int, request: httpx2.Request) -> httpx2.Response:
        if f"/api/v1/library/files/{file}" not in self.answers:
            return httpx2.Response(404, json={"detail": "File not found"})
        if file in self.unsliceable:
            return httpx2.Response(400, json={"detail": "Source file must be STL or 3MF"})
        self.slices.append((file, json.loads(request.content)))
        return httpx2.Response(202, json={"job_id": 1, "status": "pending", "status_url": "/api/v1/slice-jobs/1"})

    def cancel(self, item: int) -> httpx2.Response:
        state = self.states.get(item)
        if state is None:
            return httpx2.Response(404, json={"detail": "Queue item not found"})
        if state != "pending":
            return httpx2.Response(400, json={"detail": f"Cannot cancel item with status '{state}'"})
        self.states[item] = "cancelled"
        return httpx2.Response(200, json={"message": "Queue item cancelled"})

    def enqueue(self, request: httpx2.Request) -> httpx2.Response:
        sent = json.loads(request.content)
        wrong = [k for k, v in sent.items() if k not in QUEUE_FIELDS or not _typed(v, QUEUE_FIELDS[k])]
        mapping: list[object] = sent.get("ams_mapping") or []
        if wrong or any(not _typed(n, (int,)) for n in mapping):
            return httpx2.Response(422, json={"detail": [{"loc": ["body", *wrong], "msg": "invalid"}]})
        file, printer = sent.get("library_file_id"), sent.get("printer_id")
        if f"/api/v1/library/files/{file}" not in self.answers or f"/api/v1/printers/{printer}/status" not in self.answers:
            return httpx2.Response(404, json={"detail": "Not Found"})
        if file in self.unsliced:
            return httpx2.Response(422, json={"detail": "Only sliced files can be queued"})
        self.queued.append(sent)
        number = 100 + len(self.queued)
        self.states[number] = "pending"
        self.entries[number] = {**sent, "position": len(self.queued), "waiting_reason": None,
                                "created_at": "2026-11-20T00:00:00", "completed_at": None, "archive_id": None,
                                "printer_name": "Workshop P1S", "library_file_name": "bracket.gcode.3mf"}
        return httpx2.Response(200, json={**self.entries[number], "id": number, "status": "pending"})

    def add_file(self, request: httpx2.Request) -> httpx2.Response:
        named = re.search(rb'filename="([^"]+)"', request.content)
        assert named is not None and b'name="file"' in request.content, "the upload is the multipart field `file`"
        name = named.group(1).decode()
        if name.lower().endswith(self.refused_types):
            return httpx2.Response(415, json={"detail": "Unsupported file type"})
        data = request.content.split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n--", 1)[0]
        earlier = next((i for i, (_, d) in enumerate(self.uploaded) if d == data), None)
        self.uploaded.append((name, data))
        return httpx2.Response(200, json={
            "id": 500 + len(self.uploaded), "filename": name, "file_type": name.rsplit(".", 1)[-1].lower(),
            "file_size": len(data), "thumbnail_path": None, "metadata": None,
            "duplicate_of": None if earlier is None else 501 + earlier})

    def client(self) -> HttpBambuddy:
        return HttpBambuddy(httpx2.AsyncClient(transport=httpx2.MockTransport(self.handle), follow_redirects=False), 5, 5)


def held(household: int) -> HeldConnections:
    found = HeldConnections()
    found.connect(household, BASE, KEY, KIND)
    return found
