"""What a circuit script ends with, in the circuit image (deploy/circuit/Containerfile). The script describes the circuit
with SKiDL, importing this module first, and ends with `finish`:

    import ashley_circuit as ac
    from skidl import Net, Part
    vin, vout, gnd = Net("VIN"), Net("VOUT"), Net("GND")
    r1 = Part("Device", "R", value="10k", footprint="Resistor_SMD:R_0603_1608Metric")
    ...
    ac.finish("divider", spice=ac.spice({"vout": "v(vout)"}, cards="V1 VIN 0 DC 5"))

`finish(name)` writes into `out/`: SKiDL's netlist `<name>.net`, the KiCad schematic `<name>.kicad_sch` and project
`<name>.kicad_pro` with its `sym-lib-table`, the schematic drawn as `<name>.svg` (one SVG per sheet, without KiCad's
drawing sheet and cut to what is drawn), and `report.json`, the readout: KiCad's
electrical rules check counted per rule and severity, whether the drawn schematic joins exactly the pins the script
joined, the bill of materials, and each SPICE value asked for as a number. Nothing here says pass or fail; the app
judges the readout.

`finish(name, board=ac.board(50, 36, place={"U2": (34, 14, 0)}))` also lays the circuit out on a two-layer board, routes it
with Freerouting and runs KiCad's design rules check. It adds the board `<name>.kicad_pcb`, its 3D model `<name>.glb`,
`<name>-fab.zip` (Gerbers and drill) and `<name>-pos.csv` (pick and place), and a `board` section in the readout (`_board`
says what it holds). Nothing is moved, rerouted or excused after the check. Without `board` no file or key is added.

Every net is drawn as labels on its pins, never as routed wires: SKiDL's router has drawn wires that short two nets,
and a label-only drawing joins pins only by name. The comparison of the schematic's own netlist (from kicad-cli) with
SKiDL's is still made, so a drawing that disagrees is counted, never trusted.

Importing this module points SKiDL at KiCad's libraries and moves HOME to a scratch directory holding KiCad's library
tables, where the tools keep their caches and settings; it is removed at exit, so the working directory holds only what
the script and `finish` wrote. SKiDL's names (`Part`, `Net`, `NC`, `default_circuit`) are its own, as its docs give them."""

import atexit
import builtins
import csv
import functools
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import zipfile
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from importlib import metadata
from multiprocessing import get_context
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

if "skidl" in sys.modules:
    raise ImportError("import ashley_circuit before skidl, so SKiDL is pointed at KiCad's libraries")

KICAD_SHARE = Path("/usr/share/kicad")
SYMBOLS, FOOTPRINTS, TEMPLATES = KICAD_SHARE / "symbols", KICAD_SHARE / "footprints", KICAD_SHARE / "template"
KICAD_SERIES = "10.0"
OUT = Path("out")
REPORT = OUT / "report.json"
TOOL_TIMEOUT_S = 30
MAX_ITEMS = 5
"""Items named per ERC rule in the readout; the count is always the whole."""
MARGIN_MM = 2.54
"""Paper left around a drawn sheet: two steps of KiCad's 50 mil schematic grid."""
IGNORED_RULES = {"lib_symbol_mismatch": "ignore"}
"""`lib_symbol_mismatch` says the symbol copy in the schematic is not byte-for-byte the library's; SKiDL writes its own
copy, so it fires on every part of every generated schematic and says nothing about the design."""
EMPTY_SYMBOL_TABLE = "(sym_lib_table\n  (version 7)\n)\n"
"""The global symbol table is empty and the project's names only the libraries the schematic uses: KiCad's rules check
loads every library a table names, and all of the stock ones take it past 1 GiB."""
ANALYSES = ("op", "tran", "ac", "dc", "noise", "tf", "sens", "pz", "disto")
VALUE_MARK = "@@ashley"
SKIDL_LEFTOVERS = ("skidl_REPL.erc", "skidl_REPL.log", "skidl_REPL_sklib.py")
"""What SKiDL writes beside a script run as `python -c`: its own log and rules check, and a copy of the parts used. Its
schematic generator also writes `<name>-erc.rpt`, which `finish` removes."""

PCBNEW_PATH = "/usr/lib/python3/dist-packages"
"""Where KiCad's own Python module is; the image's system Python and the virtualenv's are the same 3.13."""
ROUTER = "freerouting-cli"
ROUTE_TIMEOUT_S = 25
"""The router's share of a run, which `runs.json` stops at `script_timeout_s`."""
MALLOC_TOP_PAD = 128 * 1024 * 1024
"""What glibc keeps of the heap it could give back, in the tools started from here. Without it KiCad's rules checks grow
and shrink their threads' heaps a page at a time, hundreds of thousands of `mprotect` calls, and in the sandbox (gVisor)
a system call is dear: a four-part board's design rules check took 12.3 s, and 4.6 s with it."""
PART_GAP_MM = 1.0
"""Left between the courtyards of parts placed by code: two default tracks (0.2 mm) and the clearance (0.2 mm) around each."""
MAX_SPOTS = 3000
"""Positions tried per part and turn; the grid coarsens on a board with more."""
MIN_STEP_MM = 0.5
RULES = {"min_clearance": "m_MinClearance", "min_track_width": "m_TrackMinWidth", "min_via_diameter": "m_ViasMinSize",
         "min_via_annular_width": "m_ViasMinAnnularWidth", "min_through_hole_diameter": "m_MinThroughDrill",
         "min_hole_clearance": "m_HoleClearance", "min_hole_to_hole": "m_HoleToHoleMin",
         "min_copper_edge_clearance": "m_CopperEdgeClearance"}
"""KiCad's Board Setup minimums `board` can set, by their name in the project file, each with its name in pcbnew. One not
set keeps KiCad's own default, read from pcbnew; the readout lists them all."""
GERBER_LAYERS = "F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts"

_SCRATCH = Path(tempfile.mkdtemp(prefix=".ashley-circuit-", dir="."))
_WORK = Path.cwd()


def _footprint_tables() -> tuple[Path, Path]:
    config = _SCRATCH / ".config" / "kicad"
    return config / KICAD_SERIES / "fp-lib-table", config / "fp-lib-table"


def _environment() -> None:
    for name in ("KICAD_SYMBOL_DIR", *(f"KICAD{n}_SYMBOL_DIR" for n in range(6, 11))):
        os.environ.setdefault(name, str(SYMBOLS))
    os.environ.setdefault("KICAD10_FOOTPRINT_DIR", str(FOOTPRINTS))
    os.environ["HOME"] = str(_SCRATCH)
    os.environ.setdefault("MALLOC_TOP_PAD_", str(MALLOC_TOP_PAD))
    tables = _SCRATCH / ".config" / "kicad" / KICAD_SERIES
    tables.mkdir(parents=True)
    for table in _footprint_tables():
        shutil.copy(TEMPLATES / "fp-lib-table", table)
    (tables / "sym-lib-table").write_text(EMPTY_SYMBOL_TABLE)


def _tidy() -> None:
    shutil.rmtree(_SCRATCH, ignore_errors=True)
    for name in SKIDL_LEFTOVERS:
        (_WORK / name).unlink(missing_ok=True)


def _plot(*args: Any, **kwargs: Any) -> Any:
    """InSpice's `plot`, loaded when first called."""
    del sys.modules["InSpice.Probe.Plot"]
    from InSpice.Probe.Plot import plot
    return plot(*args, **kwargs)


def _leave_plotting_out() -> None:
    """SKiDL imports InSpice, which loads matplotlib for its `plot` alone: most of the time the import takes in the
    sandbox."""
    module = types.ModuleType("InSpice.Probe.Plot")
    module.plot = _plot
    sys.modules[module.__name__] = module


_environment()
atexit.register(_tidy)
_leave_plotting_out()

import skidl  # noqa: E402  (must follow _environment, which SKiDL reads at import)
from schematizer.engine import sexp_schematic  # noqa: E402

skidl.set_default_tool(skidl.KICAD10)
# The generator ends by running KiCad's rules check on what it wrote and only logs that it found something; `_erc` runs
# the check on the same file, at every severity, and reports it.
sexp_schematic._validate_with_kicad_cli = lambda filepath: None


class CircuitError(Exception):
    """A tool failed to do its part; nothing was judged. The message names the tool and its last lines."""


class ToolTimeout(CircuitError):
    """A tool ran past its time."""


@dataclass(frozen=True)
class Spice:
    """The SPICE values a run asks for (`spice`)."""

    values: Mapping[str, str]
    analysis: str = "op"
    cards: str = ""
    deck: str | None = None
    measures: Mapping[str, str] = field(default_factory=dict)
    units: Mapping[str, str] = field(default_factory=dict)


def spice(values: Mapping[str, str], analysis: str = "op", cards: str = "", deck: str | None = None,
          measures: Mapping[str, str] | None = None, units: Mapping[str, str] | None = None) -> Spice:
    """Ask for SPICE values, each `name: expression` in ngspice's own terms (`v(vout)`, `-i(v1) * 1000`), evaluated after
    `analysis` (`op`, or a whole analysis line such as `tran 1u 5m` or `ac dec 20 1 1meg`). The circuit is the drawn
    schematic's own SPICE netlist plus `cards` (sources, models), or `deck` instead when given. `measures` are ngspice
    `meas` lines by name, the analysis first: `{"f3db": "ac WHEN vdb(vout)=-3 FALL=1"}`. `units` names the unit each value
    is in (`{"f3db": "Hz"}`), shown beside its number; the number is not converted."""
    first = analysis.split()[0] if analysis.split() else ""
    if first not in ANALYSES or "\n" in analysis:
        raise ValueError(f"analysis is one line starting with one of {', '.join(ANALYSES)}")
    for name in (*values, *(measures or {})):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise ValueError(f"value name {name!r} is letters, digits and underscores")
    if unknown := sorted(set(units or {}) - {*values, *(measures or {})}):
        raise ValueError(f"units name no value asked for: {', '.join(unknown)}")
    return Spice(dict(values), analysis.strip(), cards, deck, dict(measures or {}), dict(units or {}))


@dataclass(frozen=True)
class Board:
    """The board a run asks for (`board`)."""

    width: float
    height: float
    place: Mapping[str, tuple[float, float, float]]
    rules: Mapping[str, float]
    track: float


def board(width: float, height: float, place: Mapping[str, tuple[float, ...]] | None = None,
          rules: Mapping[str, float] | None = None, track: float = 0.2) -> Board:
    """Ask for a two-layer board, a `width` by `height` mm rectangle with its corner at (0, 0) and y running down.
    `place` puts a part, by reference, at `(x, y)` or `(x, y, degrees counterclockwise)`: where its footprint's origin
    goes, on the front, exactly as given even where that breaks a rule. Every other part is placed by code, near
    any pins of its nets: it does not know which pin a decoupling capacitor is for, so place those. `rules` sets what the fab can make, in mm, over KiCad's defaults (names in `RULES`); the readout
    says what was used. `track` is the width of every track."""
    if not all(math.isfinite(n) and n > 0 for n in (width, height, track)):
        raise ValueError("width, height and track are millimetres above 0")
    if unknown := sorted(set(rules or {}) - set(RULES)):
        raise ValueError(f"no such rule: {', '.join(unknown)}; the rules are {', '.join(RULES)}")
    spots: dict[str, tuple[float, float, float]] = {}
    for ref, at in (place or {}).items():
        if len(at) not in (2, 3) or not all(map(math.isfinite, at)):
            raise ValueError(f"place {ref} is (x, y) or (x, y, degrees)")
        spots[ref] = (float(at[0]), float(at[1]), float(at[2]) if len(at) == 3 else 0.0)
    return Board(float(width), float(height), spots, {k: float(v) for k, v in (rules or {}).items()}, float(track))


def _tool(*args: str, timeout: float = TOOL_TIMEOUT_S) -> str:
    try:
        done = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired as e:
        raise ToolTimeout(f"{args[0]} {args[1] if len(args) > 1 else ''} took over {timeout} s") from e
    if done.returncode != 0:
        tail = "\n".join((done.stdout + done.stderr).strip().splitlines()[-8:])
        raise CircuitError(f"{' '.join(args[:3])} failed ({done.returncode}):\n{tail}")
    return done.stdout


def _sexp(text: str) -> list[Any]:
    """`text` as nested lists of atoms (quoted strings unquoted)."""
    tokens = re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+', text)
    stack: list[list[Any]] = [[]]
    for token in tokens:
        if token == "(":
            stack.append([])
        elif token == ")":
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(re.sub(r"\\(.)", r"\1", token[1:-1]) if token.startswith('"') else token)
    return stack[0]


def _children(node: list[Any], head: str) -> list[list[Any]]:
    return [c for c in node if isinstance(c, list) and c and c[0] == head]


def _walk(node: list[Any], head: str) -> Iterable[list[Any]]:
    for child in node:
        if isinstance(child, list):
            if child and child[0] == head:
                yield child
            yield from _walk(child, head)


def _value(node: list[Any], head: str) -> str | None:
    found = _children(node, head)
    return str(found[0][1]) if found and len(found[0]) > 1 else None


def nets_of(netlist: str) -> set[frozenset[tuple[str, str]]]:
    """The nets of a KiCad netlist that join two pins or more, each as its (reference, pin) pairs. A stacked pin
    (`[1,15]`) is each of its numbers; power flags (`#` references) join nothing."""
    found: set[frozenset[tuple[str, str]]] = set()
    for net in _walk(_sexp(netlist), "net"):
        pins = set[tuple[str, str]]()
        for node in _children(net, "node"):
            ref, pin = _value(node, "ref"), _value(node, "pin")
            if ref is None or pin is None or ref.startswith("#"):
                continue
            pins |= {(ref, n.strip()) for n in pin.strip("[]").split(",")}
        if len(pins) > 1:
            found.add(frozenset(pins))
    return found


def compare(script: set[frozenset[tuple[str, str]]], drawn: set[frozenset[tuple[str, str]]]) -> dict[str, int]:
    """The script's nets against the drawing's: how many the script has, and how many each side has that the other
    does not."""
    return {"nets": len(script), "only_in_script": len(script - drawn), "only_in_schematic": len(drawn - script)}


def _erc(schematic: Path) -> dict[str, Any]:
    target = _SCRATCH / "erc.json"
    _tool("kicad-cli", "sch", "erc", "--format", "json", "--severity-all", "-o", str(target), str(schematic))
    raw = json.loads(target.read_text())
    return _counted([v for sheet in raw.get("sheets", []) for v in sheet.get("violations", [])], raw)


def _counted(violations: list[dict[str, Any]], raw: dict[str, Any]) -> dict[str, Any]:
    """KiCad's `violations` counted per rule and severity, with the checks its report `raw` says it ignored."""
    grouped: dict[tuple[str, str], list[str]] = {}
    counts: dict[tuple[str, str], int] = {}
    for violation in violations:
        key = (str(violation["type"]), str(violation["severity"]))
        counts[key] = counts.get(key, 0) + 1
        grouped.setdefault(key, []).extend(str(i.get("description", "")) for i in violation.get("items", []))
    found = [{"rule": rule, "severity": severity, "count": counts[(rule, severity)],
              "items": grouped[(rule, severity)][:MAX_ITEMS]} for rule, severity in sorted(counts)]
    return {"errors": sum(r["count"] for r in found if r["severity"] == "error"),
            "warnings": sum(r["count"] for r in found if r["severity"] == "warning"),
            "rules": found, "ignored": sorted(str(c["key"]) for c in raw.get("ignored_checks", []))}


def _bom(schematic: Path) -> list[dict[str, Any]]:
    target = _SCRATCH / "bom.csv"
    _tool("kicad-cli", "sch", "export", "bom", "--fields",
          "Reference,Value,Footprint,${SYMBOL_LIBRARY},${SYMBOL_NAME},${QUANTITY}",
          "--labels", "reference,value,footprint,library,symbol,quantity",
          "--group-by", "Value,Footprint,${SYMBOL_LIBRARY},${SYMBOL_NAME}", "--ref-range-delimiter", "",
          "-o", str(target), str(schematic))
    rows = []
    for row in csv.DictReader(io.StringIO(target.read_text())):
        rows.append({"references": [r.strip() for r in row["reference"].split(",") if r.strip()], "value": row["value"],
                     "footprint": row["footprint"], "part": f"{row['library']}:{row['symbol']}",
                     "quantity": int(row["quantity"])})
    return rows


def _path_points(data: str) -> list[tuple[float, float]]:
    """Points whose box holds the path `data`; ValueError when it holds anything but the absolute M, L, C, A and Z that
    KiCad writes."""
    token = r"[A-Za-z]|-?\d+(?:\.\d+)?"
    if re.sub(token, "", data).strip(" ,\r\n"):
        raise ValueError("unread path data")
    points: list[tuple[float, float]] = []
    command, numbers = "", []
    for word in re.findall(token, data):
        if word.isalpha():
            if word not in ("M", "L", "C", "A", "Z") or numbers:
                raise ValueError(f"unread path command {word}")
            command = word
            continue
        numbers.append(float(word))
        if len(numbers) < (7 if command == "A" else 2):
            continue
        x, y = numbers[-2:]
        if command == "A":
            # a short arc stays within its chord of its start, a long one within its diameter
            start = points[-1]
            reach = 2 * max(numbers[:2]) if numbers[3] else math.dist(start, (x, y))
            points += [(start[0] - reach, start[1] - reach), (start[0] + reach, start[1] + reach)]
        points.append((x, y))
        numbers = []
    if numbers:
        raise ValueError("path ends inside a point")
    return points


def _unseen(element: ElementTree.Element) -> bool:
    """KiCad's searchable text: the letters themselves are drawn as paths."""
    return element.tag.endswith("}text") and element.get("opacity") == "0"


def _drawn_points(svg: str) -> list[tuple[float, float]]:
    """Points whose box holds everything `svg` draws; ValueError when it draws something not measured here."""
    points: list[tuple[float, float]] = []
    for element in ElementTree.fromstring(svg).iter():
        tag, at = element.tag.rpartition("}")[2], element.attrib
        if _unseen(element):
            continue
        if at.get("transform", "translate(0 0) scale(1 1)") != "translate(0 0) scale(1 1)":
            # KiCad turns a group around its unseen text; a turned drawing would need the turn applied
            if not (tag == "g" and len(element) and all(map(_unseen, element))):
                raise ValueError("unread transform")
        if tag == "path":
            points += _path_points(at["d"])
        elif tag == "rect":
            x, y = float(at["x"]), float(at["y"])
            points += [(x, y), (x + float(at["width"]), y + float(at["height"]))]
        elif tag == "circle":
            x, y, r = float(at["cx"]), float(at["cy"]), float(at["r"])
            points += [(x - r, y - r), (x + r, y + r)]
        elif tag not in ("svg", "g", "title", "desc"):
            raise ValueError(f"unread element {tag}")
    return points


def crop(svg: str) -> str:
    """`svg`, a page KiCad drew in millimetres, sized to what is drawn on it plus `MARGIN_MM`; as given when the bounds
    of the drawing can't be found."""
    try:
        points = _drawn_points(svg)
    except (ValueError, KeyError, IndexError, ElementTree.ParseError):
        return svg
    if not points:
        return svg
    xs, ys = zip(*points)
    left, top = min(xs) - MARGIN_MM, min(ys) - MARGIN_MM
    width, height = max(xs) + MARGIN_MM - left, max(ys) + MARGIN_MM - top
    size = f'width="{width:.4f}mm" height="{height:.4f}mm" viewBox="{left:.4f} {top:.4f} {width:.4f} {height:.4f}"'
    return re.sub(r'width="[^"]*" height="[^"]*" viewBox="[^"]*"', size, svg, count=1)


def _svgs(schematic: Path) -> list[str]:
    for old in OUT.glob("*.svg"):
        old.unlink()
    _tool("kicad-cli", "sch", "export", "svg", "--exclude-drawing-sheet", "--no-background-color", "-o", str(OUT),
          str(schematic))
    drawn = sorted(OUT.glob("*.svg"))
    for sheet in drawn:
        sheet.write_text(crop(sheet.read_text()))
    return [p.as_posix() for p in drawn]


def _deck(schematic: Path, asked: Spice) -> tuple[str, list[str]]:
    """The circuit to simulate without its `.end`, and the references of parts the schematic has no model for."""
    if asked.deck is not None:
        body = asked.deck
        unmodelled: list[str] = []
    else:
        target = _SCRATCH / "schematic.cir"
        _tool("kicad-cli", "sch", "export", "netlist", "--format", "spice", "-o", str(target), str(schematic))
        body = target.read_text()
        unmodelled = sorted(line.split()[0] for line in body.splitlines()
                            if len(line.split()) == 2 and line.split()[1].startswith("__"))
    lines = [line for line in body.splitlines() if line.strip().lower() != ".end"]
    return "\n".join([*lines, asked.cards]), unmodelled


def _control(asked: Spice) -> str:
    """The `.control` block: the analysis, each measure and value, and a marked line echoing each."""
    lines = [".control", asked.analysis]
    for name, spec in asked.measures.items():
        analysis, _, rest = spec.strip().partition(" ")
        lines += [f"meas {analysis} {name} {rest}", f'echo "{VALUE_MARK} {name}" $&{name}']
    for i, (name, expression) in enumerate(asked.values.items()):
        lines += [f"let ashley_{i} = {expression}", f'echo "{VALUE_MARK} {name}" $&ashley_{i}']
    return "\n".join([*lines, ".endc", ".end"])


def _number(text: str) -> float | None:
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _simulate(schematic: Path, asked: Spice) -> dict[str, Any]:
    deck, unmodelled = _deck(schematic, asked)
    found: dict[str, Any] = {"analysis": asked.analysis, "values": {}, "failed": {}, "skipped": None,
                             "unmodelled": unmodelled, "errors": [], "units": dict(asked.units)}
    if unmodelled:
        found["skipped"] = "unmodelled_parts"
        return found
    source = _SCRATCH / "sim.cir"
    source.write_text(f"* {schematic.stem}\n{deck}\n{_control(asked)}\n")
    try:
        done = subprocess.run(["ngspice", "-b", str(source)], capture_output=True, text=True, timeout=TOOL_TIMEOUT_S,
                              check=False)
    except subprocess.TimeoutExpired as e:
        raise CircuitError(f"ngspice took over {TOOL_TIMEOUT_S} s") from e
    said: dict[str, list[str]] = {}
    for line in (done.stdout + "\n" + done.stderr).splitlines():
        if line.startswith(VALUE_MARK + " "):
            _, name, *rest = line.split()
            said[name] = rest
        elif line.lower().startswith("error"):
            found["errors"].append(line.strip())
    for name in (*asked.measures, *asked.values):
        words = said.get(name, [])
        value = _number(words[0]) if len(words) == 1 else None
        if value is not None:
            found["values"][name] = value
        else:
            found["failed"][name] = "no_value" if not words else "not_one_number"
    found["errors"] = found["errors"][:MAX_ITEMS]
    return found


def _symbol_table(schematic: Path) -> None:
    """The project's `sym-lib-table` beside `schematic`: the stock table's rows for the libraries its symbols are from."""
    used = {str(lib_id[1]).split(":")[0] for lib_id in _walk(_sexp(schematic.read_text()), "lib_id") if len(lib_id) > 1}
    stock = _children(_sexp((TEMPLATES / "sym-lib-table").read_text())[0], "lib")
    rows = [row for row in stock if _value(row, "name") in used]
    lines = [f'  (lib (name "{_value(r, "name")}") (type "{_value(r, "type")}") (uri "{_value(r, "uri")}") (options "") (descr ""))'
             for r in rows]
    (schematic.parent / "sym-lib-table").write_text("(sym_lib_table\n  (version 7)\n" + "".join(f"{x}\n" for x in lines) + ")\n")


def _project(path: Path) -> None:
    path.write_text(json.dumps({"erc": {"rule_severities": IGNORED_RULES},
                                "meta": {"filename": path.name, "version": 3}}, indent=2))


@functools.cache
def _kicad_version() -> str:
    return _tool("kicad-cli", "version").strip()


def _versions() -> dict[str, str]:
    said = _tool("ngspice", "-v")
    ngspice = re.search(r"ngspice-([0-9.]+)", said)
    return {"kicad": _kicad_version(), "skidl": metadata.version("skidl"),
            "ngspice": ngspice.group(1) if ngspice else "unknown"}


class _NoBoard(Exception):
    """The board could not be laid out: `args` are the readout's reason and its detail."""


Box = tuple[float, float, float, float]


def _meets(a: Box, b: Box, gap: float) -> bool:
    return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap


def _box(shape: Any) -> Box:
    return (shape.GetLeft() / 1e6, shape.GetTop() / 1e6, shape.GetRight() / 1e6, shape.GetBottom() / 1e6)


def _moved(box: Box, x: float, y: float) -> Box:
    return (box[0] + x, box[1] + y, box[2] + x, box[3] + y)


@dataclass
class _Turned:
    """A part at the origin at one angle: its courtyard, the areas it keeps parts out of, and its pads by net."""

    angle: float
    body: Box
    keepouts: list[Box]
    pads: list[tuple[str, float, float]]


def _turned(pcbnew: Any, part: Any, angle: float) -> _Turned:
    part.SetPosition(pcbnew.VECTOR2I(0, 0))
    part.SetOrientationDegrees(angle)
    part.BuildCourtyardCaches()
    yard = part.GetCourtyard(pcbnew.F_CrtYd)
    body = _box(yard.BBox() if yard.OutlineCount() else part.GetBoundingBox(False))
    keepouts = [_box(z.GetBoundingBox()) for z in part.Zones() if z.GetIsRuleArea()]
    pads = [(p.GetNetname(), p.GetPosition().x / 1e6, p.GetPosition().y / 1e6) for p in part.Pads() if p.GetNetname()]
    return _Turned(angle, body, keepouts, pads)


def _place(pcbnew: Any, parts: dict[str, Any], asked: Board) -> None:
    """Put each part where the script says, then the rest, largest first, each at the free spot and quarter turn where
    its pads are nearest to placed pads of the same nets."""
    bodies: list[Box] = []
    keepouts: list[Box] = []
    placed: dict[str, list[tuple[float, float]]] = {}

    def put(part: Any, turned: _Turned, x: float, y: float) -> None:
        part.SetOrientationDegrees(turned.angle)
        part.SetPosition(pcbnew.VECTOR2I_MM(x, y))
        bodies.append(_moved(turned.body, x, y))
        keepouts.extend(_moved(k, x, y) for k in turned.keepouts)
        for net, px, py in turned.pads:
            placed.setdefault(net, []).append((px + x, py + y))

    for ref, (x, y, angle) in asked.place.items():
        put(parts[ref], _turned(pcbnew, parts[ref], angle), x, y)
    rest = {ref: [_turned(pcbnew, part, a) for a in (0.0, 90.0, 180.0, 270.0)]
            for ref, part in parts.items() if ref not in asked.place}

    def size(ref: str) -> float:
        left, top, right, bottom = rest[ref][0].body
        return (right - left) * (bottom - top)

    step = max(MIN_STEP_MM, math.sqrt(asked.width * asked.height / MAX_SPOTS))
    for ref in sorted(rest, key=lambda r: (-size(r), r)):
        best: tuple[float, _Turned, float, float] | None = None
        for turned in rest[ref]:
            left, top, right, bottom = turned.body
            for row in range(int((asked.height - (bottom - top)) / step) + 1):
                for column in range(int((asked.width - (right - left)) / step) + 1):
                    x, y = column * step - left, row * step - top
                    body = _moved(turned.body, x, y)
                    if (body[2] > asked.width or body[3] > asked.height
                            or any(_meets(body, b, PART_GAP_MM) for b in bodies)
                            or any(_meets(body, k, 0.0) for k in keepouts)
                            or any(_meets(_moved(k, x, y), b, 0.0) for k in turned.keepouts for b in bodies)):
                        continue
                    cost = sum(min(abs(px + x - ox) + abs(py + y - oy) for ox, oy in placed[net])
                               for net, px, py in turned.pads if net in placed)
                    cost += 0.01 * math.hypot(x - asked.width / 2, y - asked.height / 2)
                    if best is None or cost < best[0]:
                        best = (cost, turned, x, y)
        if best is None:
            raise _NoBoard("no_room", f"{ref} does not fit on the board beside the parts already placed")
        put(parts[ref], *best[1:])


def _lay_out(name: str, asked: Board, netlist: str) -> dict[str, float]:
    """Write the placed, unrouted board, its project's rules and the router's input; the minimums used, in mm."""
    import pcbnew
    pcb = pcbnew.BOARD()
    settings = pcb.GetDesignSettings()
    minimums = {rule: asked.rules.get(rule, getattr(settings, attribute) / 1e6) for rule, attribute in RULES.items()}
    default = settings.m_NetSettings.GetDefaultNetclass()
    default.SetTrackWidth(pcbnew.FromMM(asked.track))
    for rule, attribute in RULES.items():
        setattr(settings, attribute, pcbnew.FromMM(minimums[rule]))
    project = OUT / f"{name}.kicad_pro"
    held = json.loads(project.read_text())
    held["board"] = {"design_settings": {"rules": minimums}}
    held["net_settings"] = {"classes": [{
        "name": "Default", "clearance": default.GetClearance() / 1e6, "track_width": asked.track,
        "via_diameter": default.GetViaDiameter() / 1e6, "via_drill": default.GetViaDrill() / 1e6}], "meta": {"version": 4}}
    project.write_text(json.dumps(held, indent=2))
    tree = _sexp(netlist)
    parts: dict[str, Any] = {}
    for comp in _walk(tree, "comp"):
        ref, footprint = _value(comp, "ref") or "", _value(comp, "footprint") or ""
        library, _, entry = footprint.partition(":")
        part = pcbnew.FootprintLoad(str(FOOTPRINTS / f"{library}.pretty"), entry) if entry else None
        if part is None:
            raise _NoBoard("no_footprint", f"{ref} has no footprint in KiCad's libraries: {footprint or 'none given'}")
        part.SetReference(ref)
        part.SetValue(_value(comp, "value") or "")
        part.SetFPIDAsString(footprint)
        sheet = _children(comp, "sheetpath")
        stamps = _value(sheet[0], "tstamps") if sheet else "/"
        part.SetPath(pcbnew.KIID_PATH(f"{stamps}{_value(comp, 'tstamps')}"))
        pcb.Add(part)
        parts[ref] = part
    if missing := sorted(set(asked.place) - set(parts)):
        raise _NoBoard("no_such_part", f"place names no part of the circuit: {', '.join(missing)}")
    for net in _walk(tree, "net"):
        item = pcbnew.NETINFO_ITEM(pcb, _value(net, "name") or "")
        pcb.Add(item)
        for node in _children(net, "node"):
            for pad in parts[_value(node, "ref")].Pads():
                if pad.GetNumber() == _value(node, "pin"):
                    pad.SetNet(item)
    _place(pcbnew, parts, asked)
    edge = pcbnew.PCB_SHAPE(pcb, pcbnew.SHAPE_T_RECT)
    edge.SetStart(pcbnew.VECTOR2I_MM(0.0, 0.0))
    edge.SetEnd(pcbnew.VECTOR2I_MM(asked.width, asked.height))
    edge.SetLayer(pcbnew.Edge_Cuts)
    edge.SetWidth(pcbnew.FromMM(0.1))
    pcb.Add(edge)
    pcbnew.SaveBoard(str(OUT / f"{name}.kicad_pcb"), pcb)
    if not pcbnew.ExportSpecctraDSN(pcb, str(_SCRATCH / "board.dsn")):
        raise _NoBoard("layout_failed", "KiCad wrote no input for the router")
    return minimums


def _take_routes(name: str) -> None:
    """Draw the router's tracks on the board."""
    import pcbnew
    path = str(OUT / f"{name}.kicad_pcb")
    pcb = pcbnew.LoadBoard(path)
    if not pcbnew.ImportSpecctraSES(pcb, str(_SCRATCH / "board.ses")):
        raise _NoBoard("router_failed", "KiCad could not read the router's answer")
    pcbnew.SaveBoard(path, pcb)
    (OUT / f"~{name}.kicad_pro.lck").unlink(missing_ok=True)


def _in_pcbnew(step: Any, *args: Any) -> Any:
    """`step(*args)` in a child process, so KiCad's module can neither take this one down nor keep its memory."""
    context = get_context("fork")
    mine, theirs = context.Pipe(duplex=False)

    def work() -> None:
        sys.path.append(PCBNEW_PATH)
        try:
            theirs.send((True, step(*args)))
        except _NoBoard as e:
            theirs.send((False, e.args))
        except Exception as e:
            theirs.send((False, ("layout_failed", f"{type(e).__name__}: {e}")))

    child = context.Process(target=work)
    child.start()
    theirs.close()
    try:
        done, answer = mine.recv() if mine.poll(TOOL_TIMEOUT_S) else (False, ("layout_failed", f"took over {TOOL_TIMEOUT_S} s"))
    except EOFError:
        done, answer = False, ("layout_failed", "KiCad's board module crashed")
    child.kill()
    child.join()
    if not done:
        raise _NoBoard(*answer)
    return answer


def _route(name: str) -> str:
    """Route the placed board and draw the tracks on it; the router's version."""
    answer = _SCRATCH / "board.ses"
    project, pcb = OUT / f"{name}.kicad_pro", OUT / f"{name}.kicad_pcb"
    try:
        said = _tool(ROUTER, "-de", f"{_SCRATCH / 'board.dsn'}+{project}+{pcb}", "-do", str(answer),
                     f"--user_data_path={_SCRATCH / 'freerouting'}", "--usage_and_diagnostic_data.disable_analytics=true",
                     "--logging.file.enabled=false", "--router.max_threads=1", timeout=ROUTE_TIMEOUT_S)
    except ToolTimeout as e:
        raise _NoBoard("router_timeout", str(e)) from e
    except CircuitError as e:
        raise _NoBoard("router_failed", str(e)) from e
    if not answer.is_file():
        raise _NoBoard("router_failed", "the router wrote no answer")
    _in_pcbnew(_take_routes, name)
    version = re.search(r"Freerouting CLI v([0-9.]+)", said)
    return version.group(1) if version else "unknown"


def _pad_nets(pcb: str) -> set[frozenset[tuple[str, str]]]:
    """The nets of a KiCad board file that join two pads or more, each as its (reference, pad) pairs."""
    joined: dict[str, set[tuple[str, str]]] = {}
    for part in _walk(_sexp(pcb), "footprint"):
        ref = next((str(p[2]) for p in _children(part, "property") if p[1] == "Reference"), "")
        for pad in _children(part, "pad"):
            if (net := _value(pad, "net")) and pad[1]:
                joined.setdefault(str(_children(pad, "net")[0][-1]), set()).add((ref, str(pad[1])))
    return {frozenset(pads) for pads in joined.values() if len(pads) > 1}


def _only_libraries(netlist: str) -> None:
    """Cut the footprint tables to the libraries `netlist` uses: the design rules check loads every library they name,
    and all of the stock ones take it past 1 GiB."""
    used = {(_value(comp, "footprint") or "").partition(":")[0] for comp in _walk(_sexp(netlist), "comp")}
    rows = [line for line in (TEMPLATES / "fp-lib-table").read_text().splitlines()
            if not line.strip().startswith("(lib ") or _value(_sexp(line)[0], "name") in used]
    for table in _footprint_tables():
        table.write_text("\n".join(rows) + "\n")


def _fab(name: str, pcb: Path) -> dict[str, str]:
    """The files a fab is sent: Gerbers and drill in one zip, and the pick-and-place table."""
    plots = _SCRATCH / "fab"
    plots.mkdir()
    _tool("kicad-cli", "pcb", "export", "gerbers", "--layers", GERBER_LAYERS, "--no-protel-ext", "-o", f"{plots}/", str(pcb))
    _tool("kicad-cli", "pcb", "export", "drill", "-o", f"{plots}/", str(pcb))
    bundle, positions = OUT / f"{name}-fab.zip", OUT / f"{name}-pos.csv"
    _tool("kicad-cli", "pcb", "export", "pos", "--format", "csv", "--units", "mm", "-o", str(positions), str(pcb))
    with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED) as packed:
        for plot in sorted(plots.iterdir()):
            packed.write(plot, plot.name)
    return {"fab": bundle.as_posix(), "positions": positions.as_posix()}


def _board(name: str, asked: Board, netlist: str) -> dict[str, Any]:
    """Lay out, route and check the board of the drawn schematic's `netlist`; the readout's `board` section.

    `reason` is null only for a board that was routed whole and checked; otherwise it is `no_footprint`, `no_such_part`,
    `no_room`, `layout_failed`, `router_failed`, `router_timeout`, `not_checked`, `unrouted` or `export_failed`, with
    `detail` for a person. `drc` is KiCad's design rules check in the terms of `erc`, `parity` its comparison with the
    schematic in the same terms, `unrouted` the connections left open and `connectivity` the nets each side has that the
    other lacks; each is null when it was not found out, never 0. Fab files are made only when `reason` is null; a rule
    broken is counted in `drc` and does not stop them."""
    for old in (f"{name}.kicad_pcb", f"{name}.glb", f"{name}-fab.zip", f"{name}-pos.csv"):
        (OUT / old).unlink(missing_ok=True)
    _only_libraries(netlist)
    pcb, model = OUT / f"{name}.kicad_pcb", OUT / f"{name}.glb"
    found: dict[str, Any] = {
        "width": asked.width, "height": asked.height, "layers": 2, "track": asked.track, "placed": sorted(asked.place),
        "minimums": None, "reason": None, "detail": None, "drc": None, "parity": None, "unrouted": None,
        "connectivity": None, "files": {},
        "tools": {"kicad": _kicad_version(), "freerouting": None}}
    try:
        found["minimums"] = _in_pcbnew(_lay_out, name, asked, netlist)
        found["tools"]["freerouting"] = _route(name)
    except _NoBoard as e:
        found["reason"], found["detail"] = e.args
    if not pcb.is_file():
        return found
    found["files"]["board"] = pcb.as_posix()
    try:
        target = _SCRATCH / "drc.json"
        _tool("kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "--schematic-parity", "-o", str(target), str(pcb))
        raw = json.loads(target.read_text())
        found["drc"] = _counted(raw["violations"], raw)
        found["parity"] = _counted(raw["schematic_parity"], raw)
        found["unrouted"] = len(raw["unconnected_items"])
        joined = compare(nets_of(netlist), _pad_nets(pcb.read_text()))
        found["connectivity"] = {"nets": joined["nets"], "only_in_schematic": joined["only_in_script"],
                                 "only_in_board": joined["only_in_schematic"]}
    except (CircuitError, KeyError, ValueError) as e:
        found["reason"], found["detail"] = found["reason"] or "not_checked", found["detail"] or str(e)
    if found["unrouted"] and found["reason"] is None:
        found["reason"], found["detail"] = "unrouted", f"{found['unrouted']} connections have no track"
    try:
        _tool("kicad-cli", "pcb", "export", "glb", "--include-tracks", "--include-pads", "--include-zones",
              "--include-silkscreen", "--include-soldermask", "-o", str(model), str(pcb))
        found["files"]["model"] = model.as_posix()
        if found["reason"] is None:
            found["files"] |= _fab(name, pcb)
    except CircuitError as e:
        found["reason"], found["detail"] = found["reason"] or "export_failed", found["detail"] or str(e)
    return found


def _board_line(found: dict[str, Any]) -> str:
    drc, joined = found["drc"], found["connectivity"]
    said = "unchecked" if drc is None else f"drc_errors={drc['errors']} drc_warnings={drc['warnings']}"
    nets = "unknown" if joined is None else joined["only_in_schematic"] + joined["only_in_board"]
    unrouted = "unknown" if found["unrouted"] is None else found["unrouted"]
    return f"ashley_circuit: board {said} unrouted={unrouted} connectivity_mismatches={nets} reason={found['reason'] or 'none'}"


def finish(name: str = "circuit", spice: Spice | None = None, board: Board | None = None) -> dict[str, Any]:
    """Write the netlist, schematic, project, SVG and readout of the circuit the script built, into `out/`, and return
    the readout; with `board`, the board and its files too. Raises CircuitError when a tool the schematic needs fails,
    before any readout is written; a board that fails says why in its own section."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ValueError("name is letters, digits, - and _")
    OUT.mkdir(exist_ok=True)
    for net in builtins.default_circuit.nets:
        net.stub = True
    netlist, schematic = OUT / f"{name}.net", OUT / f"{name}.kicad_sch"
    skidl.generate_netlist(file_=str(netlist))
    skidl.generate_schematic(filepath=str(OUT), top_name=name)
    Path(f"{name}-erc.rpt").unlink(missing_ok=True)
    if not schematic.is_file():
        raise CircuitError("SKiDL wrote no schematic")
    _project(OUT / f"{name}.kicad_pro")
    _symbol_table(schematic)
    drawn = _SCRATCH / "drawn.net"
    _tool("kicad-cli", "sch", "export", "netlist", "-o", str(drawn), str(schematic))
    readout = {
        "kind": "circuit", "name": name, "tools": _versions(), "erc": _erc(schematic),
        "connectivity": compare(nets_of(netlist.read_text()), nets_of(drawn.read_text())),
        "bom": _bom(schematic), "spice": None if spice is None else _simulate(schematic, spice),
        "files": {"schematic": schematic.as_posix(), "project": f"{OUT.as_posix()}/{name}.kicad_pro",
                  "netlist": netlist.as_posix(), "svg": _svgs(schematic)}}
    if board is not None:
        readout["board"] = _board(name, board, drawn.read_text())
    (OUT / f"{name}.kicad_prl").unlink(missing_ok=True)
    REPORT.write_text(json.dumps(readout, indent=2))
    erc = readout["erc"]
    print(f"ashley_circuit: erc errors={erc['errors']} warnings={erc['warnings']} "
          f"connectivity_mismatches={readout['connectivity']['only_in_script'] + readout['connectivity']['only_in_schematic']} "
          f"bom_lines={len(readout['bom'])}")
    if board is not None:
        print(_board_line(readout["board"]))
    return readout
