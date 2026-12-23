"""Serves the built shell harness with real answers for its capture piece: `?capture=<name>` is that file of a directory,
read by the app's own code for whatever window is asked. From `app/`:
`PYTHONPATH=. python web/harness/shell/captures.py <outdir> <directory of capture files>`, then open
`/chat/5?capture=glitch.vcd` on port 8099. A name that is no file there answers as that state (`too_slow`).
`<name>.json` beside a file adds to the piece's body."""

import json
import sys
from hashlib import sha256
from pathlib import Path

import uvicorn
from ashley import main, services
from ashley.api.capture_models import CaptureShown
from ashley.api.captures import shown
from ashley.files.intake import key_of
from ashley.files.memory import MemoryStore
from ashley.files.store import ObjectStore
from ashley.workshop.capture import reference_of
from ashley.workshop.model import Owner, Piece, Place, Text
from ashley.workshop.stored_file import StoredFile, body_of
from fastapi import FastAPI
from fastapi.responses import FileResponse

OUT, FILES = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
OWNER = Owner(1, 1)
STORE = MemoryStore()
services.register(ObjectStore, STORE)
# `main` comes first: the api package's models import each other, and load only in the app's own order.
app = FastAPI(title=main.__name__)


@app.get("/harness/capture")
async def capture(name: str, buckets: int, start: float | None = None, end: float | None = None) -> CaptureShown:
    path = FILES / Path(name).name
    if not path.is_file():
        return CaptureShown.model_validate({"state": name})
    data, beside = path.read_bytes(), path.with_suffix(".json")
    sha = sha256(data).hexdigest()
    STORE.objects[key_of(OWNER.household_id, sha)] = data
    ref = reference_of(json.dumps({"file": 51, **(json.loads(beside.read_text()) if beside.is_file() else {})}))
    assert ref is not None
    held = Piece(51, "file", Text(name, body_of(StoredFile(sha, len(data), "text/plain", name))), 1, Place(0, "medium"), 51)
    return await shown(OWNER, 31, 50, ref, [held], start, end, buckets)


@app.get("/{path:path}")
async def page(path: str) -> FileResponse:
    asked = (OUT / path).resolve()
    return FileResponse(asked if asked.is_file() and asked.is_relative_to(OUT) else OUT / "index.html")


uvicorn.run(app, host="127.0.0.1", port=8099, log_level="warning")
