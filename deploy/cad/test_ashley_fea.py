"""Tests of the weak-points study `ashley_cad.show` runs (`ashley_fea`, `ashley_fem`), in the CAD image as test_ashley_cad.py's
are. The solver is held to a closed-form answer: a cantilever's tip deflection (Euler-Bernoulli plus the shear term) and
root bending stress. Studies are solved only in a simulation run, one given a `sim.json`."""

import json
import struct
import unittest

from test_ashley_cad import glb_json, run

L, B, H, FORCE = 100.0, 10.0, 10.0, 50.0
E, NU = 2200.0, 0.35
"""The PLA row of materials.json: Young's modulus in MPa and the assumed Poisson ratio."""
ASKED = {"profile": "fea", "max_nodes": 6000, "budget_s": 40}
"""A `sim.json` at the image's ceiling."""
SIM = json.dumps(ASKED)

CANTILEVER = """
from build123d import Axis, Box
from ashley_cad import show, study
beam = Box({L}, {B}, {H})
ends = beam.faces().sort_by(Axis.X)
study("beam", "{material}", {{"wall": ends[0]}}, {{"tip": (ends[-1], (0, 0, -{force}))}}{extra})
show(("beam", beam, "structural"))
"""


def cantilever(extra: str = "", material: str = "PLA", force: float = FORCE) -> str:
    return CANTILEVER.format(L=L, B=B, H=H, material=material, force=force, extra=extra)


def report_of(extra: str = "", material: str = "PLA", force: float = FORCE, sim: str | None = SIM) -> tuple[dict, object]:
    done, out = run(cantilever(extra, material, force), sim=sim)
    assert done.returncode == 0, done.stderr
    return json.loads((out / "report.json").read_text()), out


class Cantilever(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.report, cls.out = report_of(", mesh_mm=2.8")
        cls.entry = cls.report["fea"]["studies"][0]

    def test_the_tip_deflection_is_the_beam_formula_within_three_percent(self) -> None:
        inertia = B * H ** 3 / 12
        bending = FORCE * L ** 3 / (3 * E * inertia)
        shear = FORCE * L / (5 / 6 * E / (2 * (1 + NU)) * B * H)
        self.assertLess(abs(self.entry["max_deflection_mm"] / (bending + shear) - 1), 0.03)

    def test_the_root_stress_is_the_beam_formula_within_five_percent(self) -> None:
        root = FORCE * L * (H / 2) / (B * H ** 3 / 12)
        self.assertLess(abs(self.entry["peak_von_mises_mpa"] / root - 1), 0.05)

    def test_the_peak_is_at_the_wall_end_and_on_a_bending_surface(self) -> None:
        x, _, z = self.entry["peak"]["point_mm"]
        self.assertLess(x, -L / 2 + 0.1 * L)
        self.assertAlmostEqual(abs(z), H / 2, places=3)
        self.assertEqual(self.entry["peak"]["nearest_named_face"], "wall")

    def test_the_safety_factor_is_the_across_layer_range_over_the_peak(self) -> None:
        sf, peak = self.entry["safety_factor"], self.entry["peak_von_mises_mpa"]
        self.assertAlmostEqual(sf["low"], 33.6 / peak, places=2)
        self.assertAlmostEqual(sf["high"], 37.6 / peak, places=2)
        self.assertEqual(self.entry["basis"]["assumed"], ["poisson_ratio"])
        self.assertIn("across", self.entry["basis"]["note"])

    def test_a_safety_factor_under_the_minimum_is_a_failed_check(self) -> None:
        check = next(c for c in self.report["checks"] if c["name"] == "fea_safety_factor:beam")
        self.assertEqual((check["op"], check["target"], check["rests_on"]), (">=", 2.0, []))
        self.assertAlmostEqual(check["actual"], self.entry["safety_factor"]["low"])

    def test_double_the_force_doubles_the_stress(self) -> None:
        double, _ = report_of(", mesh_mm=2.8", force=2 * FORCE)
        self.assertAlmostEqual(double["fea"]["studies"][0]["peak_von_mises_mpa"] / self.entry["peak_von_mises_mpa"], 2.0, places=3)

    def test_the_stress_view_is_a_glb_with_a_colour_per_vertex(self) -> None:
        self.assertEqual(self.entry["view"], "stress_beam.glb")
        data = (self.out / "stress_beam.glb").read_bytes()
        self.assertEqual(data[:4], b"glTF")
        self.assertEqual(struct.unpack("<I", data[8:12])[0], len(data))
        doc = glb_json(self.out / "stress_beam.glb")
        attributes = doc["meshes"][0]["primitives"][0]["attributes"]
        self.assertEqual(doc["accessors"][attributes["COLOR_0"]]["count"], doc["accessors"][attributes["POSITION"]]["count"])

    def test_the_mesh_and_time_are_reported(self) -> None:
        mesh = self.entry["mesh"]
        self.assertEqual(mesh["size_mm"], 2.8)
        self.assertGreater(mesh["nodes"], 1000)
        self.assertGreater(self.entry["seconds"], 0)


class Default(unittest.TestCase):
    def test_a_thin_part_with_no_mesh_size_is_coarsened_to_fit_the_node_limit_and_says_so(self) -> None:
        script = """
from build123d import Axis, Box, Cylinder, Pos
from ashley_cad import show, study
b = Pos(0, 0, 1.5) * Box(50, 30, 3) + Pos(0, -13.5, 21.5) * Box(50, 3, 40)
for x in (-15, 15):
    b -= Pos(x, 5, 1.5) * Cylinder(2.2, 10)
faces = b.faces().sort_by(Axis.Z)
study("bracket", "PETG", {"mount": faces[0]}, {"pull": (faces[-1], (0, -30, 0))})
show(("bracket", b, "structural"))
"""
        done, out = run(script, sim=SIM)
        self.assertEqual(done.returncode, 0, done.stderr)
        entry = json.loads((out / "report.json").read_text())["fea"]["studies"][0]
        self.assertIsNone(entry["skip_reason"])
        self.assertLessEqual(entry["mesh"]["nodes"], 6000)
        self.assertGreater(entry["mesh"]["size_mm"], entry["mesh"]["mean_thickness_mm"])
        self.assertLess(entry["mesh"]["elements_through_thickness"], 1.0)


class OneThread(unittest.TestCase):
    def test_the_solve_runs_on_one_blas_thread(self) -> None:
        script = """
import ashley_fem
from threadpoolctl import threadpool_info
real = ashley_fem.spsolve
def seen(*args, **kwargs):
    print("threads", sorted({pool["num_threads"] for pool in threadpool_info()}))
    return real(*args, **kwargs)
ashley_fem.spsolve = seen
""" + cantilever(", mesh_mm=2.8")
        done, _ = run(script, sim=SIM)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("threads [1]", done.stdout)


class Skipped(unittest.TestCase):
    def skipped(self, extra: str = "", material: str = "PLA", sim: str = SIM) -> tuple[dict, dict]:
        report, out = report_of(extra, material, sim=sim)
        return report["fea"]["studies"][0], report

    def assert_no_numbers(self, entry: dict, report: dict, reason: str) -> None:
        self.assertEqual(entry["skip_reason"], reason)
        self.assertTrue(entry["detail"])
        self.assertEqual(set(entry), {"part", "material", "skip_reason", "detail"})
        self.assertFalse([c for c in report["checks"] if c["name"].startswith("fea_")])

    def test_a_mesh_over_the_node_limit_is_too_large_and_has_no_stress(self) -> None:
        self.assert_no_numbers(*self.skipped(", mesh_mm=2.8, max_nodes=500"), "too_large")

    def test_the_runs_node_limit_holds_where_the_study_asks_for_more(self) -> None:
        sim = json.dumps({**ASKED, "max_nodes": 500})
        self.assert_no_numbers(*self.skipped(", mesh_mm=2.8, max_nodes=5000", sim=sim), "too_large")

    def test_a_budget_too_small_for_the_solve_is_over_time(self) -> None:
        self.assert_no_numbers(*self.skipped(", mesh_mm=2.8", sim=json.dumps({**ASKED, "budget_s": 1})), "over_time")

    def test_the_studies_of_a_run_share_its_budget(self) -> None:
        script = """
import ashley_fea, ashley_fem
later, clock, solve = [0.0], ashley_fea.time.monotonic, ashley_fem.solve
def slow(*args):
    later[0] += 50.0
    return solve(*args)
ashley_fea.time.monotonic = lambda: clock() + later[0]
ashley_fem.solve = slow
""" + cantilever(", mesh_mm=2.8").replace("show((", 'study("beam", "PLA", {{"wall": ends[0]}}, {{"tip": (ends[-1], (0, 0, -1))}}, mesh_mm=2.8)\nshow(('
                                             ).replace("{{", "{").replace("}}", "}")
        done, out = run(script, sim=SIM)
        self.assertEqual(done.returncode, 0, done.stderr)
        first, second = json.loads((out / "report.json").read_text())["fea"]["studies"]
        self.assertIsNone(first["skip_reason"])
        self.assertEqual(second["skip_reason"], "over_time")

    def test_a_material_that_is_not_in_the_file_is_unknown(self) -> None:
        self.assert_no_numbers(*self.skipped(material="Unobtainium"), "unknown_material")

    def test_a_face_of_another_shape_is_not_found(self) -> None:
        script = """
from build123d import Axis, Box
from ashley_cad import show, study
beam, other = Box(100, 10, 10), Box(30, 30, 30)
ends = beam.faces().sort_by(Axis.X)
study("beam", "PLA", {"wall": ends[0]}, {"tip": (other.faces()[0], (0, 0, -5))})
show(("beam", beam, "structural"))
"""
        done, out = run(script, sim=SIM)
        self.assertEqual(done.returncode, 0, done.stderr)
        report = json.loads((out / "report.json").read_text())
        self.assert_no_numbers(report["fea"]["studies"][0], report, "face_not_found")

    def test_a_study_without_a_fixed_face_is_refused_before_anything_is_solved(self) -> None:
        done, _ = run("from build123d import Box\nfrom ashley_cad import study\nstudy('b', 'PLA', {}, {'t': (Box(1, 1, 1).faces()[0], (0, 0, 1))})")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("at least one fixed face", done.stderr)

    def test_a_script_with_no_study_has_the_same_report_in_a_simulation_run_and_has_no_fea_section(self) -> None:
        script = "from build123d import Box\nfrom ashley_cad import show\nshow(Box(5, 5, 5))"
        (plain, out), (asked, sim_out) = run(script), run(script, sim=SIM)
        self.assertEqual((plain.returncode, asked.returncode), (0, 0), plain.stderr + asked.stderr)
        self.assertEqual((out / "report.json").read_bytes(), (sim_out / "report.json").read_bytes())
        self.assertNotIn("fea", json.loads((out / "report.json").read_text()))


class NotAsked(unittest.TestCase):
    def test_a_run_with_no_sim_json_lists_each_study_and_solves_none(self) -> None:
        script = cantilever().replace("show((", 'study("beam", "Unobtainium", {"a": ends[0]}, {"b": (ends[-1], (0, 0, -1))})\nshow((')
        done, out = run(script)
        self.assertEqual(done.returncode, 0, done.stderr)
        report = json.loads((out / "report.json").read_text())
        studies = report["fea"]["studies"]
        self.assertEqual([(s["part"], s["material"], s["skip_reason"]) for s in studies],
                         [("beam", "PLA", "not_asked"), ("beam", "Unobtainium", "not_asked")])
        self.assertEqual({k for s in studies for k in s}, {"part", "material", "skip_reason", "detail"})
        self.assertFalse([c for c in report["checks"] if c["name"].startswith("fea_")])
        self.assertFalse(list(out.glob("stress_*")))


class BadSim(unittest.TestCase):
    def test_show_stops_with_the_error_and_writes_no_report_even_with_no_study(self) -> None:
        done, out = run("from build123d import Box\nfrom ashley_cad import show\nshow(Box(5, 5, 5))", sim="{")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("sim.json cannot be read", done.stderr)
        self.assertFalse((out / "report.json").exists())

    def test_anything_but_the_profile_and_two_limits_within_the_ceiling_is_refused(self) -> None:
        refused = [("{", "cannot be read"), ("[]", "profile"), (json.dumps({"max_nodes": 10, "budget_s": 10}), "profile"),
                   (json.dumps({**ASKED, "profile": "cfd"}), "profile")]
        for key, most in (("max_nodes", 6000), ("budget_s", 40)):
            says = f"{key} is a whole number from 1 to {most}"
            refused += [(json.dumps({**ASKED, key: v}), says) for v in (0, -1, 1.5, 10.0, True, "10", None, most + 1)]
            refused.append((json.dumps({k: v for k, v in ASKED.items() if k != key}), says))
        script = f"""
from pathlib import Path
import ashley_cad, ashley_fea
for sim, says in {refused!r}:
    Path("sim.json").write_text(sim)
    try:
        ashley_cad.limits()
    except ValueError as e:
        assert "sim.json" in str(e) and says in str(e), (sim, str(e))
    else:
        raise AssertionError(f"taken: {{sim}}")
Path("sim.json").write_text({SIM!r})
assert ashley_cad.limits() == ashley_fea.Limits(6000, 40)
"""
        done, _ = run(script)
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
