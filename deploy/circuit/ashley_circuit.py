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

Every net is drawn as labels on its pins, never as routed wires: SKiDL's router has drawn wires that short two nets,
and a label-only drawing joins pins only by name. The comparison of the schematic's own netlist (from kicad-cli) with
SKiDL's is still made, so a drawing that disagrees is counted, never trusted.

Importing this module points SKiDL at KiCad's libraries and moves HOME to a scratch directory holding KiCad's library
tables, where the tools keep their caches and settings; it is removed at exit, so the working directory holds only what
the script and `finish` wrote. SKiDL's names (`Part`, `Net`, `NC`, `default_circuit`) are its own, as its docs give them."""

import atexit
import builtins
import csv
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from importlib import metadata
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

_SCRATCH = Path(tempfile.mkdtemp(prefix=".ashley-circuit-", dir="."))
_WORK = Path.cwd()
TMP_NAME = ".ashley-tmp"
"""The directory in the working directory that the image's `/tmp` points at, for ngspice's `tmpfile()`."""


def _environment() -> None:
    for name in ("KICAD_SYMBOL_DIR", *(f"KICAD{n}_SYMBOL_DIR" for n in range(6, 11))):
        os.environ.setdefault(name, str(SYMBOLS))
    os.environ.setdefault("KICAD10_FOOTPRINT_DIR", str(FOOTPRINTS))
    os.environ["HOME"] = str(_SCRATCH)
    tables = _SCRATCH / ".config" / "kicad" / KICAD_SERIES
    tables.mkdir(parents=True)
    for where in (tables, tables.parent):
        shutil.copy(TEMPLATES / "fp-lib-table", where / "fp-lib-table")
    (tables / "sym-lib-table").write_text(EMPTY_SYMBOL_TABLE)
    (_WORK / TMP_NAME).mkdir(exist_ok=True)


def _tidy() -> None:
    shutil.rmtree(_SCRATCH, ignore_errors=True)
    shutil.rmtree(_WORK / TMP_NAME, ignore_errors=True)
    for name in SKIDL_LEFTOVERS:
        (_WORK / name).unlink(missing_ok=True)


_environment()
atexit.register(_tidy)

import skidl  # noqa: E402  (must follow _environment, which SKiDL reads at import)

skidl.set_default_tool(skidl.KICAD10)


class CircuitError(Exception):
    """A tool failed to do its part; nothing was judged. The message names the tool and its last lines."""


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


def _tool(*args: str) -> str:
    try:
        done = subprocess.run(args, capture_output=True, text=True, timeout=TOOL_TIMEOUT_S, check=False)
    except subprocess.TimeoutExpired as e:
        raise CircuitError(f"{args[0]} {args[1] if len(args) > 1 else ''} took over {TOOL_TIMEOUT_S} s") from e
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
    grouped: dict[tuple[str, str], list[str]] = {}
    counts: dict[tuple[str, str], int] = {}
    for sheet in raw.get("sheets", []):
        for violation in sheet.get("violations", []):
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


def _versions() -> dict[str, str]:
    said = _tool("ngspice", "-v")
    ngspice = re.search(r"ngspice-([0-9.]+)", said)
    return {"kicad": _tool("kicad-cli", "version").strip(), "skidl": metadata.version("skidl"),
            "ngspice": ngspice.group(1) if ngspice else "unknown"}


def finish(name: str = "circuit", spice: Spice | None = None) -> dict[str, Any]:
    """Write the netlist, schematic, project, SVG and readout of the circuit the script built, into `out/`, and return
    the readout. Raises CircuitError when a tool fails, before any readout is written."""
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
    (OUT / f"{name}.kicad_prl").unlink(missing_ok=True)
    REPORT.write_text(json.dumps(readout, indent=2))
    erc = readout["erc"]
    print(f"ashley_circuit: erc errors={erc['errors']} warnings={erc['warnings']} "
          f"connectivity_mismatches={readout['connectivity']['only_in_script'] + readout['connectivity']['only_in_schematic']} "
          f"bom_lines={len(readout['bom'])}")
    return readout
