"""Keeping a bench run's artifacts: each one the sandbox brought back is judged by its bytes and stored as any
file is (`ashley.files.intake.take`), and the run records what was kept. Bytes and names are people's data and are never
logged.

A circuit's schematic drawing is the one SVG kept, and only here: an upload that is SVG stays `text/plain`. An SVG can
hold script, so what makes this one safe is how `api.files` serves every link that is not an image's: as an attachment,
`nosniff`, under `Content-Security-Policy: sandbox; default-src 'none'`. The page draws it with `<img>`, which runs no
script and loads nothing; opened by its own address it is saved, not rendered."""

import logging
import re
from dataclasses import replace
from pathlib import PurePosixPath

from .. import logs
from ..files import config as files_config
from ..files.config import FilesConfig
from ..files.intake import Refused, Stored, take
from ..files.store import StoreUnavailable
from .model import Artifact, NewRun, Output

log = logging.getLogger("ashley.runs")
FILES = files_config.load()
SVG = "image/svg+xml"
TEXT = "text/plain"
TYPES = {".glb": "model/gltf-binary", ".stl": "model/stl", ".3mf": "model/3mf",
         ".svg": SVG, ".net": TEXT, ".kicad_sch": TEXT, ".kicad_pro": TEXT, ".kicad_pcb": TEXT,
         ".zip": "application/zip", ".csv": "text/csv"}
"""The media type each artifact suffix (every profile's `artifact_suffixes`) must have by its bytes."""
_SVG_ROOT = re.compile(rb"\s*(?:<\?xml[^>]*\?>\s*)?(?:<!DOCTYPE[^>\[]*>\s*)?<svg[\s/>]")


async def keep(new: NewRun, run_id: int, output: Output, config: FilesConfig = FILES) -> tuple[Output, tuple[Artifact, ...]]:
    """`output` without its artifacts' bytes, and the artifacts kept. Only a bench run keeps any. One the files judge not
    to be what its suffix says, or that the store cannot take (after the first of those, none is tried), is named in
    `skipped` instead. Logs `runs.artifacts` with the run and counts for a bench run whose output had any."""
    if not output.artifacts:
        return output, ()
    if new.bench is None:
        return replace(output, artifacts={}, skipped=(*output.skipped, *sorted(output.artifacts))), ()
    kept: list[Artifact] = []
    unkept: list[str] = []
    store_down = False
    for name, data in sorted(output.artifacts.items()):
        if store_down:
            unkept.append(name)
            continue
        try:
            stored = await _take(new.household_id, name, data, config)
        except Refused as e:
            logs.warning(log, "runs.artifact_dropped", run=run_id, reason=e.reason)
            unkept.append(name)
        except StoreUnavailable:
            logs.warning(log, "runs.artifact_dropped", run=run_id, reason="store_unavailable")
            unkept.append(name)
            store_down = True
        else:
            kept.append(Artifact(name, stored.sha256, stored.size, stored.media_type))
    logs.info(log, "runs.artifacts", run=run_id, kept=len(kept), dropped=len(unkept), bytes=sum(a.size for a in kept))
    return replace(output, artifacts={}, skipped=(*output.skipped, *unkept)), tuple(kept)


async def _take(household_id: int, name: str, data: bytes, config: FilesConfig) -> Stored:
    """Keep `data` as what `name`'s suffix says it is. Raises as `intake.take`, and `type_mismatch` for a `.svg` that is
    not an SVG document. An SVG is text to `sniff`, so it is judged as text and typed here."""
    kind = TYPES[PurePosixPath(name).suffix.lower()]
    if kind != SVG:
        return await take(household_id, data, name, kind, config)
    if not _SVG_ROOT.match(data):
        raise Refused("type_mismatch")
    stored = await take(household_id, data, name, TEXT, config)
    return replace(stored, media_type=SVG)
