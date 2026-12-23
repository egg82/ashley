"""A circuit run's files reach the person: the schematic drawing, netlist, KiCad files and a board's own the circuit profile names come
back through the runner's line, are kept as artifacts, each typed by its bytes, and are linked
on the wire, errors or not. The drawing can hold script, so its link is served as an attachment under a sandboxing CSP,
and no upload becomes SVG."""

import asyncio
import io
import json
import zipfile
from dataclasses import replace
from pathlib import Path

import httpx2
from fastapi import FastAPI

from bench_run_support import OK, Box, world
from kept_support import KEY, wired
from ashley import services
from ashley.api import files as files_api
from ashley.api.bench_report_models import artifact_of
from ashley.api.bench_run_models import piece_run_of
from ashley.files.intake import take
from ashley.runs import config, envelope, runner
from ashley.runs.artifacts import FILES, TYPES, keep
from ashley.runs.model import BenchRun, Job, NewRun, Output
from ashley.runs.pod_spec import manifest
from ashley.runs.runs import Runs
from ashley.workshop.commands import Add, Run
from ashley.workshop.model import By, Owner, Text
from ashley.workshop.run_piece import run_piece
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import household, person, run

IMAGE = "registry.test/ashley-circuit@sha256:" + "e" * 64
READOUT = (Path(__file__).parent / "circuit_readouts" / "divider_undriven.json").read_text()
SVG = (b'<?xml version="1.0" standalone="no"?>\n <!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" \n "http://www.w3.org/'
       b'Graphics/SVG/1.1/DTD/svg11.dtd"> \n<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>')


def zipped() -> bytes:
    held = io.BytesIO()
    with zipfile.ZipFile(held, "w") as z:
        z.writestr("d-F_Cu.gbr", "G04*")
    return held.getvalue()


FAB, TABLE = zipped(), b"Ref,Val,Package,PosX,PosY,Rot,Side\n"
BOARD = {"out/d-fab.zip": FAB, "out/d-pos.csv": TABLE, "out/d.glb": b"glTF\x02\x00\x00\x00", "out/d.kicad_pcb": b"(kicad_pcb)"}
MADE = BOARD | {"out/d.kicad_pro": b'{"meta": {}}', "out/d.kicad_sch": b"(kicad_sch)", "out/d.net": b"(export)",
        "out/d.svg": SVG}
TYPED = {"out/d-fab.zip": "application/zip", "out/d-pos.csv": "text/csv", "out/d.glb": "model/gltf-binary",
         "out/d.kicad_pcb": "text/plain", "out/d.kicad_pro": "text/plain", "out/d.kicad_sch": "text/plain", "out/d.net": "text/plain",
         "out/d.svg": "image/svg+xml"}
BENCH = NewRun(1, None, None, None, "circuit", "s", bench=BenchRun(1, 1, 1, 1))


def circuits() -> config.RunsConfig:
    return config.load().with_image("circuit", IMAGE)


def test_every_suffix_a_profile_carries_has_a_type_to_hold_it_to() -> None:
    assert set(TYPES) == {s for p in config.load().languages.values() for s in p.artifact_suffixes}


def test_the_circuit_pods_line_carries_its_files_and_keeps_the_report_as_text(tmp_path: Path) -> None:
    cfg = circuits()
    env = {e["name"]: e["value"] for e in manifest(Job("run-1", "circuit", "s"), cfg, "r", "gvisor")
           ["spec"]["containers"][0]["env"]}
    work, out = tmp_path / "work", tmp_path / "out"
    (work / "out").mkdir(parents=True)
    out.mkdir()
    for stream in ("stdout", "stderr"):
        (out / stream).write_bytes(b"")
    (work / "out/report.json").write_text(READOUT)
    (work / "out/model.stl").write_bytes(b"not a circuit's artifact")
    for name, data in MADE.items():
        (work / name).write_bytes(data)
    said = runner.line(0, False, out, work, json.loads(env["ASHLEY_LIMITS"]))
    profile = cfg.languages["circuit"]
    got = envelope.parse(said, cfg, profile.artifact_bytes, profile.artifact_suffixes)
    assert got is not None and got.artifacts == MADE and got.skipped == ()
    assert set(got.files) == {"out/report.json", "out/model.stl"}


def test_the_drawing_is_typed_svg_and_served_so_nothing_in_it_runs() -> None:
    wired()

    async def scenario() -> None:
        _, kept = await keep(BENCH, 7, replace(OK, artifacts=MADE))
        assert {a.name: a.media_type for a in kept} == TYPED
        linked = {a.name: artifact_of(1, a, KEY.encode()).url or "" for a in kept}
        app = FastAPI()
        app.include_router(files_api.router)
        async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url="http://test") as client:
            got = await client.get(linked["out/d.svg"])
        assert got.content == SVG and got.headers["content-type"] == "image/svg+xml"
        assert got.headers["content-disposition"] == "attachment"
        assert got.headers["content-security-policy"] == "sandbox; default-src 'none'"
        assert got.headers["x-content-type-options"] == "nosniff"

    asyncio.run(scenario())


def test_the_fab_zip_and_the_table_are_served_as_downloads_only() -> None:
    wired()

    async def scenario() -> None:
        _, kept = await keep(BENCH, 7, replace(OK, artifacts=BOARD))
        linked = {a.name: artifact_of(1, a, KEY.encode()).url or "" for a in kept}
        app = FastAPI()
        app.include_router(files_api.router)
        async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url="http://test") as client:
            for name, data in (("out/d-fab.zip", FAB), ("out/d-pos.csv", TABLE)):
                got = await client.get(linked[name])
                assert got.content == data and got.headers["content-disposition"] == "attachment"
                assert got.headers["x-content-type-options"] == "nosniff"

    asyncio.run(scenario())


def test_a_boards_file_that_is_something_else_is_left_out() -> None:
    wired()

    async def scenario() -> None:
        wrong = {"a.zip": b"not a zip", "b.glb": b"(kicad_pcb)", "c.csv": b"\x89PNG\r\n\x1a\n"}
        output, kept = await keep(BENCH, 7, replace(OK, artifacts=wrong))
        assert kept == () and output.skipped == ("a.zip", "b.glb", "c.csv")

    asyncio.run(scenario())


def test_a_svg_that_is_something_else_is_left_out_and_an_uploaded_one_stays_text() -> None:
    wired()

    async def scenario() -> None:
        output, kept = await keep(BENCH, 7, replace(OK, artifacts={"a.svg": b"<html><svg/></html>", "b.net": b"\x89PNG\r\n\x1a\n"}))
        assert kept == () and output.skipped == ("a.svg", "b.net")
        assert (await take(1, SVG, "x.svg", "image/svg+xml", FILES)).media_type == "text/plain"

    asyncio.run(scenario())


def test_an_errored_run_hands_over_its_files_and_the_next_starts_without_them(db_url: str) -> None:
    wired()
    home = household(db_url)
    alana = Owner(home, person(db_url, home))
    errored = Output("ran", 0, "", "", False, {"out/report.json": READOUT, "out/old.net": "stale", "keep.txt": "1"}, (),
                     MADE)
    box = Box(outputs=[errored], offered=("python", "circuit"))

    async def scenario() -> None:
        async with world(db_url, box):
            shop = services.get(Workshop)
            bench = await shop.open(alana, "b")
            await shop.apply(alana, bench.id, Add(By(alana.person_id), "circuit", Text("d", "import ashley_circuit"), "medium"))
            await run_piece(alana, bench.id, Run(By(alana.person_id), 1, 1, "circuit"), config=circuits())
            last = (await services.get(Runs).last_on_bench(alana.household_id, bench.id))[1]
            wire = piece_run_of(last, b"k" * 32).run_output
            assert wire is not None and wire.circuit is not None and not wire.circuit.done
            assert {a.name: a.media_type for a in wire.artifacts} == TYPED and all(a.url for a in wire.artifacts)
            await run_piece(alana, bench.id, Run(By(alana.person_id), 1, 1, "circuit"), config=circuits())
            assert set(box.jobs[1].files) == {"keep.txt"}

    run(scenario())
