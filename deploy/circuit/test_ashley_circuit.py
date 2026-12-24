"""Tests of ashley_circuit, run in the circuit image (it needs kicad-cli, SKiDL and ngspice, which the CI test image does
not hold):

    podman run --rm --read-only --network=none --user 65534 --tmpfs /work:rw,mode=1777 --tmpfs /tmp:rw,mode=1777 -w /work \
      -v $PWD/test_ashley_circuit.py:/test/test_ashley_circuit.py:ro \
      -v $PWD/test_ashley_board.py:/test/test_ashley_board.py:ro localhost/ashley-circuit:test \
      python -m unittest discover -v -s /test

Each case runs a script as the sandbox does: a fresh `python -B -c` with a `/tmp` of its own, in an empty working directory whose environment holds
only PATH, HOME (the working directory) and LANG."""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DIVIDER = """
import ashley_circuit as ac
from skidl import *
vin, vout, gnd = Net("VIN"), Net("VOUT"), Net("GND")
r1 = Part("Device", "R", value="10k", footprint="Resistor_SMD:R_0603_1608Metric")
r2 = Part("Device", "R", value="10k", footprint="Resistor_SMD:R_0603_1608Metric")
vin & r1 & vout & r2 & gnd
{extra}
ac.finish("divider"{spice})
"""

FLAGS = """
for net in (vin, gnd):
    Part("power", "PWR_FLAG")[1] += net
"""

ESP32 = """
import ashley_circuit as ac
from skidl import *
vin, v33, gnd, en = Net("VIN"), Net("+3V3"), Net("GND"), Net("EN")
reg = Part("Regulator_Linear", "AMS1117-3.3", footprint="Package_TO_SOT_SMD:SOT-223-3_TabPin2")
esp = Part("RF_Module", "ESP32-WROOM-32E", footprint="RF_Module:ESP32-WROOM-32")
cin = Part("Device", "C", value="10u", footprint="Capacitor_SMD:C_0805_2012Metric")
cout = Part("Device", "C", value="22u", footprint="Capacitor_SMD:C_0805_2012Metric")
cdec = Part("Device", "C", value="100n", footprint="Capacitor_SMD:C_0402_1005Metric")
ren = Part("Device", "R", value="10k", footprint="Resistor_SMD:R_0402_1005Metric")
cen = Part("Device", "C", value="1u", footprint="Capacitor_SMD:C_0402_1005Metric")
vin += reg["VI"], cin[1]
v33 += reg["VO"], cout[1], cdec[1], esp["VDD"], ren[1]
gnd += reg["GND"], cin[2], cout[2], cdec[2], esp["GND"], cen[2]
en += esp["EN"], ren[2], cen[1]
for pin in esp.pins:
    if not pin.is_connected():
        pin += NC
for net in (vin, gnd):
    Part("power", "PWR_FLAG")[1] += net
ac.finish("board")
"""


TWO_PARTS = """
import ashley_circuit as ac
from skidl import *
vin, gnd = Net("VIN"), Net("GND")
r1 = Part("Device", "R", value="1k", footprint="Resistor_SMD:R_0603_1608Metric")
d1 = Part("Device", "LED", value="red", footprint="LED_SMD:LED_0603_1608Metric")
vin & r1 & d1 & gnd
ac.finish("two")
"""

WIDE = """
import ashley_circuit as ac
from skidl import *
nets = [Net(f"N{i}") for i in range(31)]
for i in range(30):
    r = Part("Device", "R", value="1k", footprint="Resistor_SMD:R_0603_1608Metric")
    nets[i] += r[1]
    nets[i + 1] += r[2]
ac.finish("wide")
"""


def view_box(svg: str) -> list[float]:
    return [float(n) for n in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]


def run(script: str) -> tuple[subprocess.CompletedProcess[str], Path]:
    work = Path(tempfile.mkdtemp(dir="/work"))
    env = {"PATH": os.environ["PATH"], "HOME": str(work), "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, "-B", "-c", script], cwd=work, env=env, capture_output=True, text=True,
                          timeout=120)
    return done, work


def report(work: Path) -> dict:
    return json.loads((work / "out" / "report.json").read_text())


def rules(found: dict) -> dict[tuple[str, str], int]:
    return {(r["rule"], r["severity"]): r["count"] for r in found["erc"]["rules"]}


class BareDivider(unittest.TestCase):
    """A divider whose ground has nothing driving it: KiCad's ERC must say so."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.done, cls.work = run(DIVIDER.format(extra="", spice=""))
        assert cls.done.returncode == 0, cls.done.stderr
        cls.found = report(cls.work)

    def test_the_known_violation_is_reported_as_an_error(self) -> None:
        self.assertGreaterEqual(rules(self.found).get(("power_pin_not_driven", "error"), 0), 1)
        self.assertGreaterEqual(self.found["erc"]["errors"], 1)

    def test_the_totals_are_the_sum_of_the_rules(self) -> None:
        for severity, total in (("error", "errors"), ("warning", "warnings")):
            self.assertEqual(sum(r["count"] for r in self.found["erc"]["rules"] if r["severity"] == severity),
                             self.found["erc"][total])

    def test_files_are_written_and_named(self) -> None:
        out = self.work / "out"
        for name in ("divider.kicad_sch", "divider.kicad_pro", "sym-lib-table", "divider.net", "divider.svg", "report.json"):
            self.assertTrue((out / name).is_file(), name)
        self.assertIn("<svg", (out / "divider.svg").read_text()[:2000])
        self.assertTrue((out / "divider.kicad_sch").read_text().startswith("(kicad_sch"))
        self.assertEqual(self.found["files"]["schematic"], "out/divider.kicad_sch")
        self.assertEqual(self.found["files"]["svg"], ["out/divider.svg"])

    def test_the_bom_groups_like_parts(self) -> None:
        self.assertEqual(self.found["bom"], [{"references": ["R1", "R2"], "value": "10k",
                                              "footprint": "Resistor_SMD:R_0603_1608Metric", "part": "Device:R",
                                              "quantity": 2}])

    def test_the_drawn_schematic_joins_what_the_script_joined(self) -> None:
        self.assertEqual(self.found["connectivity"]["only_in_script"], 0)
        self.assertEqual(self.found["connectivity"]["only_in_schematic"], 0)
        self.assertEqual(self.found["connectivity"]["nets"], 1)

    def test_the_tools_say_their_versions(self) -> None:
        self.assertEqual(self.found["tools"]["kicad"], "10.0.8")
        self.assertEqual(self.found["tools"]["skidl"], "3.0.0")
        self.assertEqual(self.found["tools"]["ngspice"], "44.2")

    def test_nothing_but_the_outputs_is_left_behind(self) -> None:
        self.assertEqual(sorted(p.name for p in self.work.iterdir()), ["out"])

    def test_no_spice_section_when_none_was_asked(self) -> None:
        self.assertIsNone(self.found["spice"])


class FlaggedDivider(unittest.TestCase):
    """The same divider with its rails flagged as driven, and the SPICE values asked of it."""

    @classmethod
    def setUpClass(cls) -> None:
        spice = (', spice=ac.spice({"out": "v(vout)", "supply_ma": "-i(v1) * 1000", "nothing": "v(nosuch)"}, '
                 'cards="V1 VIN 0 DC 5", units={"out": "V"})')
        cls.done, cls.work = run(DIVIDER.format(extra=FLAGS, spice=spice))
        assert cls.done.returncode == 0, cls.done.stderr
        cls.found = report(cls.work)

    def test_no_erc_errors(self) -> None:
        self.assertEqual(self.found["erc"]["errors"], 0, self.found["erc"])

    def test_spice_values_come_back_as_numbers(self) -> None:
        spice = self.found["spice"]
        self.assertEqual(spice["analysis"], "op")
        self.assertEqual(spice["units"], {"out": "V"})
        self.assertAlmostEqual(spice["values"]["out"], 2.5, places=6)
        self.assertAlmostEqual(spice["values"]["supply_ma"], 0.25, places=6)

    def test_a_value_ngspice_cannot_give_is_named_as_failed(self) -> None:
        self.assertNotIn("nothing", self.found["spice"]["values"])
        self.assertEqual(self.found["spice"]["failed"], {"nothing": "no_value"})


class OwnDeck(unittest.TestCase):
    def test_a_measure_over_a_given_deck_comes_back_as_a_number(self) -> None:
        deck = "V1 in 0 AC 1\nR1 in out 1k\nC1 out 0 1u"
        spice = (f', spice=ac.spice({{}}, analysis="ac dec 50 1 100k", deck={deck!r}, '
                 'measures={"f3db": "ac WHEN vdb(out)=-3 FALL=1"})')
        done, work = run(DIVIDER.format(extra=FLAGS, spice=spice))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertAlmostEqual(report(work)["spice"]["values"]["f3db"], 1 / (2 * 3.14159265 * 1e3 * 1e-6), delta=2.0)


class Esp32Board(unittest.TestCase):
    """A 3.3 V regulator feeding an ESP32 module, decoupled, with its enable pulled up: a clean ERC."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.done, cls.work = run(ESP32)
        assert cls.done.returncode == 0, cls.done.stderr
        cls.found = report(cls.work)

    def test_it_passes_erc(self) -> None:
        self.assertEqual(self.found["erc"]["errors"], 0, self.found["erc"])

    def test_stacked_ground_pins_join_the_ground_net(self) -> None:
        self.assertEqual((self.found["connectivity"]["only_in_script"], self.found["connectivity"]["only_in_schematic"]),
                         (0, 0))
        self.assertEqual(self.found["connectivity"]["nets"], 4)

    def test_the_project_names_only_the_libraries_it_uses(self) -> None:
        table = (self.work / "out" / "sym-lib-table").read_text()
        self.assertEqual(sorted(re.findall(r'\(name "([^"]+)"\)', table)), ["Device", "RF_Module", "Regulator_Linear", "power"])

    def test_the_bom_lists_every_part_once(self) -> None:
        parts = {r["part"]: r for r in self.found["bom"]}
        self.assertEqual(parts["RF_Module:ESP32-WROOM-32E"]["quantity"], 1)
        self.assertEqual(sum(r["quantity"] for r in self.found["bom"]), 7)
        self.assertEqual(sorted(r["value"] for r in self.found["bom"] if r["part"] == "Device:C"),
                         ["100n", "10u", "1u", "22u"])

    def test_spice_of_a_schematic_with_unmodelled_parts_is_skipped_by_name(self) -> None:
        done, work = run(ESP32.replace('ac.finish("board")', 'ac.finish("board", spice=ac.spice({"v": "v(+3v3)"}))'))
        self.assertEqual(done.returncode, 0, done.stderr)
        spice = report(work)["spice"]
        self.assertEqual(spice["skipped"], "unmodelled_parts")
        self.assertEqual(spice["unmodelled"], ["U1", "U2"])
        self.assertEqual(spice["values"], {})


class DrawnSheet(unittest.TestCase):
    """The SVG holds the drawing alone: no drawing sheet, and no more paper than it needs."""

    def sheet_of(self, script: str, name: str) -> str:
        done, work = run(script)
        self.assertEqual(done.returncode, 0, done.stderr)
        return (work / "out" / f"{name}.svg").read_text()

    def assert_cut_to_the_drawing(self, svg: str, parts: tuple[str, ...]) -> None:
        import ashley_circuit as ac
        left, top, width, height = view_box(svg)
        xs, ys = zip(*ac._drawn_points(svg))
        for edge, gap in (("left", min(xs) - left), ("top", min(ys) - top), ("right", left + width - max(xs)),
                          ("bottom", top + height - max(ys))):
            self.assertAlmostEqual(gap, ac.MARGIN_MM, delta=0.01, msg=edge)
        self.assertIn(f'width="{width:.4f}mm" height="{height:.4f}mm"', svg)
        self.assertNotIn("Generated with SKiDL", svg)
        for part in parts:
            self.assertIn(f"<desc>{part}</desc>", svg)

    def test_a_two_part_circuit(self) -> None:
        svg = self.sheet_of(TWO_PARTS, "two")
        self.assert_cut_to_the_drawing(svg, ("R1", "D1"))
        self.assertLess(view_box(svg)[2], 100)

    def test_the_esp32_board(self) -> None:
        self.assert_cut_to_the_drawing(self.sheet_of(ESP32, "board"), ("U1", "U2", "C1", "R1"))

    def test_a_circuit_wider_than_it_is_tall(self) -> None:
        svg = self.sheet_of(WIDE, "wide")
        self.assert_cut_to_the_drawing(svg, ("R1", "R30"))
        self.assertGreater(view_box(svg)[2], 1.5 * view_box(svg)[3])

    def test_the_bounds_take_in_circles_and_arcs(self) -> None:
        import ashley_circuit as ac
        page = ('<svg xmlns="http://www.w3.org/2000/svg" width="297mm" height="210mm" viewBox="0 0 297 210">'
                '<circle cx="50" cy="50" r="10"/><path d="M80 50 A5 5 0.0 0 0 90 50"/></svg>')
        left, top, width, height = view_box(ac.crop(page))
        self.assertEqual((round(left, 2), round(top, 2)), (37.46, 37.46))
        self.assertGreater(left + width, 90 + ac.MARGIN_MM - 0.01)
        self.assertGreater(top + height, 60 + ac.MARGIN_MM - 0.01)

    def test_a_drawing_whose_bounds_cannot_be_found_keeps_its_page(self) -> None:
        import ashley_circuit as ac
        for drawn in ('<image x="1" y="1" width="5" height="5"/>', '<path d="M1 1 l5 5"/>',
                      '<g transform="rotate(90)"><path d="M1 1 L2 2"/></g>', ""):
            page = ('<svg xmlns="http://www.w3.org/2000/svg" width="297mm" height="210mm" viewBox="0 0 297 210">'
                    f'{drawn and drawn + '<rect x="1" y="1" width="2" height="2"/>'}</svg>')
            self.assertEqual(ac.crop(page), page, drawn)


class Connectivity(unittest.TestCase):
    """The comparison of the script's netlist with the drawn schematic's, which must be able to fail."""

    def test_a_net_the_drawing_split_is_counted_on_both_sides(self) -> None:
        import ashley_circuit as ac
        script = {frozenset({("R1", "2"), ("R2", "1"), ("C1", "1")})}
        drawn = {frozenset({("R1", "2"), ("R2", "1")})}
        self.assertEqual(ac.compare(script, drawn), {"nets": 1, "only_in_script": 1, "only_in_schematic": 1})

    def test_stacked_pin_numbers_are_one_pin_each(self) -> None:
        import ashley_circuit as ac
        text = '(export (nets (net (code "1") (name "GND") (node (ref "U2") (pin "[1,15]")) (node (ref "C1") (pin "2")))))'
        self.assertEqual(ac.nets_of(text), {frozenset({("U2", "1"), ("U2", "15"), ("C1", "2")})})

    def test_flags_and_single_pins_are_not_nets(self) -> None:
        import ashley_circuit as ac
        text = ('(export (nets (net (code "1") (name "A") (node (ref "#FLG1") (pin "1")) (node (ref "R1") (pin "1")))'
                ' (net (code "2") (name "B") (node (ref "R1") (pin "2")) (node (ref "R2") (pin "1")))))')
        self.assertEqual(ac.nets_of(text), {frozenset({("R1", "2"), ("R2", "1")})})


class Cheap(unittest.TestCase):
    """What a sandbox run pays for in system calls, which gVisor makes dear: none of it changes what is checked."""

    def said(self, script: str) -> str:
        done, _ = run(script)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.strip().splitlines()[-1]

    def test_no_tool_is_run_twice_to_the_same_end(self) -> None:
        watch = ("import atexit, subprocess\nreal, ran = subprocess.run, []\n"
                 "subprocess.run = lambda args, *a, **k: ran.append(list(args)) or real(args, *a, **k)\n"
                 "atexit.register(lambda: print(sum(c[1:3] == ['sch', 'erc'] for c in ran), "
                 "sum(c[1:] == ['version'] for c in ran)))\n")
        script = DIVIDER.format(extra=FLAGS, spice=", board=ac.board(20, 15)")
        self.assertEqual(self.said(watch + script), "1 1")

    def test_importing_loads_no_plotting_library(self) -> None:
        self.assertEqual(self.said("import ashley_circuit, sys\nprint('matplotlib' in sys.modules)"), "False")

    def test_inspices_plot_is_still_its_own_when_called(self) -> None:
        script = ("import ashley_circuit, InSpice\ntry:\n    InSpice.plot(None)\nexcept AttributeError:\n    pass\n"
                  "import sys\nprint(sys.modules['InSpice.Probe.Plot'].__file__.endswith('Plot.py'))")
        self.assertEqual(self.said(script), "True")

    def test_the_tools_keep_the_memory_they_free(self) -> None:
        script = "import ashley_circuit, os\nprint(os.environ.get('MALLOC_TOP_PAD_'))"
        self.assertEqual(self.said(script), str(128 * 1024 * 1024))

    def test_the_fonts_are_already_listed(self) -> None:
        home = Path(tempfile.mkdtemp(dir="/work"))
        subprocess.run(["fc-list"], env={"HOME": str(home)}, capture_output=True, check=True)
        self.assertEqual([p.name for p in home.glob(".cache/fontconfig/*.cache-*")], [])


class Order(unittest.TestCase):
    def test_importing_skidl_first_fails_with_the_fix(self) -> None:
        done, _ = run("import skidl\nimport ashley_circuit\n")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("import ashley_circuit before skidl", done.stderr)


if __name__ == "__main__":
    unittest.main()
