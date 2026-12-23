"""Tests of the board ashley_circuit lays out, run in the circuit image as test_ashley_circuit.py says. Each case is a
whole script: KiCad's own design rules check judges the board Freerouting routed."""

import csv
import json
import struct
import unittest
import zipfile

from test_ashley_circuit import DIVIDER, ESP32, FLAGS, report, run

ESP32_BOARD = ESP32.replace('ac.finish("board")', '''ac.finish("board", board=ac.board(
    56, 40, place={"U2": (28, 16)}, rules={"min_through_hole_diameter": 0.2}))''')


def divider(board: str) -> str:
    return DIVIDER.format(extra=FLAGS, spice=f", board=ac.board({board})")


def counts(section: dict) -> dict[tuple[str, str], int]:
    return {(r["rule"], r["severity"]): r["count"] for r in section["rules"]}


class Case(unittest.TestCase):
    script = ""

    @classmethod
    def setUpClass(cls) -> None:
        cls.done, cls.work = run(cls.script)
        assert cls.done.returncode == 0, cls.done.stderr
        cls.found = report(cls.work)
        cls.board = cls.found.get("board")


class Esp32Board(Case):
    """The regulator and the ESP32 module on a board, the module placed by the script and the rest by code."""

    script = ESP32_BOARD

    def test_it_is_routed_whole_and_breaks_no_rule(self) -> None:
        self.assertIsNone(self.board["reason"], self.board["detail"])
        self.assertEqual((self.board["drc"]["errors"], self.board["unrouted"]), (0, 0), self.board["drc"])

    def test_the_tracks_are_on_the_board(self) -> None:
        self.assertIn("(segment", (self.work / "out" / "board.kicad_pcb").read_text())

    def test_it_joins_what_the_schematic_joins(self) -> None:
        self.assertEqual(self.board["connectivity"], {"nets": 4, "only_in_schematic": 0, "only_in_board": 0})
        self.assertEqual(self.board["parity"]["errors"], 0, self.board["parity"])

    def test_the_minimums_are_the_scripts_over_kicads_defaults(self) -> None:
        self.assertEqual(self.board["minimums"]["min_through_hole_diameter"], 0.2)
        self.assertEqual(self.board["minimums"]["min_copper_edge_clearance"], 0.5)

    def test_the_tools_say_their_versions(self) -> None:
        self.assertEqual(self.board["tools"], {"kicad": "10.0.8", "freerouting": "2.6.0"})

    def test_the_fab_files_hold_every_layer_and_part(self) -> None:
        out = self.work / "out"
        with zipfile.ZipFile(out / "board-fab.zip") as fab:
            names = fab.namelist()
            self.assertIn("X", fab.read("board-F_Cu.gbr").decode())
        for layer in ("F_Cu", "B_Cu", "F_Mask", "B_Mask", "F_Paste", "B_Paste", "F_Silkscreen", "B_Silkscreen", "Edge_Cuts"):
            self.assertIn(f"board-{layer}.gbr", names)
        self.assertIn("board.drl", names)
        with (out / "board-pos.csv").open() as f:
            self.assertEqual({row["Ref"] for row in csv.DictReader(f)}, {"U1", "U2", "C1", "C2", "C3", "C4", "R1"})

    def test_the_model_is_a_glb_with_a_mesh(self) -> None:
        data = (self.work / "out" / "board.glb").read_bytes()
        self.assertEqual(data[:4], b"glTF")
        length = struct.unpack("<I", data[12:16])[0]
        self.assertTrue(json.loads(data[20:20 + length])["meshes"])

    def test_nothing_but_the_outputs_is_left_behind(self) -> None:
        self.assertEqual([p.name for p in self.work.iterdir()], ["out"])
        self.assertEqual(sorted(p.name for p in (self.work / "out").iterdir()),
                         ["board-fab.zip", "board-pos.csv", "board.glb", "board.kicad_pcb", "board.kicad_pro",
                          "board.kicad_sch", "board.net", "board.svg", "report.json", "sym-lib-table"])


class Shorted(Case):
    """Two resistors placed one on the other, so pads of different nets touch."""

    script = divider('20, 15, place={"R1": (8, 7), "R2": (8.8, 7)}')

    def test_the_short_is_an_error(self) -> None:
        self.assertGreaterEqual(counts(self.board["drc"]).get(("shorting_items", "error"), 0), 1, self.board["drc"])
        self.assertGreaterEqual(self.board["drc"]["errors"], 1)


class Unrouted(Case):
    """A part placed off the board, where no track can reach it."""

    script = divider('20, 15, place={"R1": (8, 7), "R2": (40, 7)}')

    def test_it_is_counted_and_is_the_reason(self) -> None:
        self.assertEqual(self.board["reason"], "unrouted", self.board["detail"])
        self.assertGreaterEqual(self.board["unrouted"], 1)

    def test_no_fab_files_are_made(self) -> None:
        self.assertEqual(sorted(self.board["files"]), ["board", "model"])
        self.assertFalse((self.work / "out" / "divider-fab.zip").exists())


class NoRoom(Case):
    script = divider("3, 3")

    def test_it_says_so_and_claims_nothing(self) -> None:
        self.assertEqual(self.board["reason"], "no_room")
        for unknown in ("drc", "parity", "unrouted", "connectivity"):
            self.assertIsNone(self.board[unknown], unknown)
        self.assertEqual(self.board["files"], {})


class NoBoard(Case):
    """A script that asks for no board."""

    script = DIVIDER.format(extra=FLAGS, spice="")

    def test_the_readout_and_the_files_are_the_schematics_alone(self) -> None:
        self.assertEqual(sorted(self.found), ["bom", "connectivity", "erc", "files", "kind", "name", "spice", "tools"])
        self.assertEqual(sorted(p.name for p in (self.work / "out").iterdir()),
                         ["divider.kicad_pro", "divider.kicad_sch", "divider.net", "divider.svg", "report.json",
                          "sym-lib-table"])
        self.assertEqual(sorted(json.loads((self.work / "out" / "divider.kicad_pro").read_text())), ["erc", "meta"])
        self.assertNotIn("board", self.done.stdout)


class Asking(unittest.TestCase):
    def test_a_rule_kicad_does_not_have_is_refused(self) -> None:
        import ashley_circuit as ac
        with self.assertRaises(ValueError):
            ac.board(10, 10, rules={"min_hole": 0.2})


if __name__ == "__main__":
    unittest.main()
