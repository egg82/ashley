"""Tests of the tolerance fit `ashley_cad.show` runs, in the CAD image as test_ashley_cad.py's are. A fit is run only in a
tolerance run, one given a `sim.json` of that profile."""

import json
import unittest

from test_ashley_cad import run

ASKED = {"profile": "tolerance", "max_corners": 64, "budget_s": 40}
HEAD = "from build123d import Box, Cylinder, Pos\nfrom ashley_cad import check, measured, real, show\n"


def row(name: str, value: float, tolerance: float | None = None, source: str = "bound") -> dict:
    return {"name": name, "value": value, "unit": "mm", "source": source,
            **({} if tolerance is None else {"tolerance": tolerance})}


FORM = {"kind": "choice", "name": "shaft_form", "label": "Shaft", "value": "round", "source": "guessed"}
SHAFT = {"items": [row("shaft_d", 10.0, 0.2), FORM]}

SLEEVE = HEAD + """
sleeve = Cylinder(8, 20) - Cylinder((measured("shaft_d") + 0.1) / 2, 20)
shaft = Cylinder(real("shaft_d") / 2, 30)
show(("sleeve", sleeve, "fit"), ("shaft", shaft, "reference", "shaft_form"))
"""


def fitted(script: str, *rows: dict, sim: dict = ASKED, **given: object) -> dict:
    """The report of a tolerance run of `script` over the facts `rows`, or over the shaft's when none are given."""
    done, out = run(script, facts={"items": [*rows, FORM]} if rows else SHAFT, sim=json.dumps(sim), **given)
    assert done.returncode == 0, done.stderr
    return json.loads((out / "report.json").read_text())


def checks(section: dict) -> dict[str, dict]:
    return {c["name"]: c for c in section["checks"]}


class SleeveAndShaft(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.report = fitted(SLEEVE)
        cls.fit = cls.report["tolerance"]

    def test_it_holds_at_the_middle_and_fails_at_the_largest_shaft_alone(self) -> None:
        self.assertEqual(checks(self.fit), {"parts_apart:sleeve:shaft": {
            "name": "parts_apart:sleeve:shaft", "rests_on": ["shaft_form"], "middle": True, "holds": False,
            "fails_at": [{"shaft_d": 10.2}], "fails_total": 1, "absent_at": [], "absent_total": 0}})
        self.assertEqual((self.fit["skip_reason"], self.fit["corners"], self.fit["built"]), (None, 2, 2))
        self.assertEqual(self.fit["varied"], [{"name": "shaft_d", "low": 9.8, "high": 10.2, "guessed": False}])

    def test_the_reports_own_checks_and_parts_are_the_middle_runs(self) -> None:
        design, out = run(SLEEVE, facts=SHAFT)
        assert design.returncode == 0, design.stderr
        plain = json.loads((out / "report.json").read_text())
        self.assertNotIn("tolerance", plain)
        self.assertEqual({k: v for k, v in self.report.items() if k != "tolerance"}, plain)
        self.assertEqual([c["actual"] for c in self.report["checks"]], [0.0])


class Real(unittest.TestCase):
    def test_outside_a_fit_it_is_the_measured_value_and_checks_rest_on_it(self) -> None:
        script = HEAD + 'check("same", real("a"), "==", measured("a"))\nshow(Box(1, 1, 1))\n'
        for sim in (None, json.dumps({"profile": "motion", "max_steps": 10, "budget_s": 10})):
            done, out = run(script, facts={"items": [row("a", 3.0, 0.5)]}, sim=sim)
            assert done.returncode == 0, done.stderr
            [found] = json.loads((out / "report.json").read_text())["checks"]
            self.assertEqual((found["actual"], found["target"], found["rests_on"]), (3.0, 3.0, ["a"]))

    def test_measured_stays_at_the_middle_while_real_goes_to_each_end(self) -> None:
        script = HEAD + 'd = real("a")\ncheck("gap", d - measured("a"), "==", 0.0)\nshow(Box(1, 1, 1))\n'
        found = checks(fitted(script, row("a", 3.0, 0.5))["tolerance"])["gap"]
        self.assertEqual((found["middle"], found["fails_at"]), (True, [{"a": 2.5}, {"a": 3.5}]))


class Corners(unittest.TestCase):
    TWO = HEAD + 'check("sum", real("a") + real("b") + real("c"), "<=", 6.2)\nshow(Box(measured("d"), 1, 1))\n'
    ROWS = (row("a", 1.0, 0.1), row("b", 2.0, 0.2, "guessed"), row("c", 3.0), row("d", 4.0, 0.1))

    def test_every_corner_of_the_ranged_names_read_through_real_is_run(self) -> None:
        fit = fitted(self.TWO, *self.ROWS)["tolerance"]
        self.assertEqual([(v["name"], v["guessed"]) for v in fit["varied"]], [("a", False), ("b", True)])
        self.assertEqual((fit["exact"], fit["corners"], fit["built"]), (["c"], 4, 4))
        self.assertEqual(checks(fit)["sum"]["fails_at"], [{"a": 1.1, "b": 2.2}])

    def test_a_fit_that_holds_at_every_corner_holds(self) -> None:
        fit = fitted(self.TWO.replace("6.2", "6.4"), *self.ROWS)["tolerance"]
        self.assertTrue(checks(fit)["sum"]["holds"])

    def test_a_long_list_of_corners_is_cut_and_counted(self) -> None:
        script = HEAD + 'check("low", real("a") + real("b") + real("c"), "<", 0.0)\nshow(Box(1, 1, 1))\n'
        found = checks(fitted(script, row("a", 1.0, 0.1), row("b", 2.0, 0.2), row("c", 3.0, 0.1))["tolerance"])["low"]
        self.assertEqual((len(found["fails_at"]), found["fails_total"]), (4, 8))


class NotAPass(unittest.TestCase):
    def test_no_ranged_name_read_through_real(self) -> None:
        script = HEAD + 'check("x", real("c") + measured("a"), ">", 0.0)\nshow(Box(1, 1, 1))\n'
        fit = fitted(script, row("a", 1.0, 0.1), row("c", 3.0))["tolerance"]
        self.assertEqual((fit["skip_reason"], fit["exact"], fit["checks"], fit["corners"]), ("nothing_ranged", ["c"], [], 0))

    def test_more_corners_than_the_cap_runs_none(self) -> None:
        script = HEAD + 'open("ran", "a").write("x")\nx = real("a") + real("b")\nshow(Box(1, 1, 1))\n'
        fit = fitted(script, row("a", 1.0, 0.1), row("b", 2.0, 0.2), sim={**ASKED, "max_corners": 3})["tolerance"]
        self.assertEqual((fit["skip_reason"], fit["corners"], fit["built"], fit["checks"]), ("too_many_corners", 4, 0, []))
        self.assertIn("a, b", fit["detail"])

    def test_a_corner_the_script_raises_at_is_not_built_and_nothing_holds(self) -> None:
        script = HEAD + 'd = real("a")\nassert d < 1.05, "too big"\ncheck("x", d, ">", 0.0)\nshow(Box(1, 1, 1))\n'
        fit = fitted(script, row("a", 1.0, 0.1))["tolerance"]
        self.assertEqual(fit["not_built"], [{"at": {"a": 1.1}, "error": "AssertionError: too big"}])
        self.assertEqual((fit["not_built_total"], fit["built"], checks(fit)["x"]["holds"]), (1, 1, False))

    def test_corners_the_budget_does_not_reach_are_over_time(self) -> None:
        script = HEAD + ('import time\nif real("a") + real("b") != measured("a") + measured("b"): time.sleep(0.7)\n'
                         'check("x", 1.0, ">", 0.0)\nshow(Box(1, 1, 1))\n')
        fit = fitted(script, row("a", 1.0, 0.1), row("b", 2.0, 0.2), sim={**ASKED, "budget_s": 1})["tolerance"]
        self.assertEqual((fit["built"], fit["over_time_total"], fit["over_time"][0]), (1, 3, {"a": 0.9, "b": 2.2}))
        self.assertFalse(checks(fit)["x"]["holds"])

    def test_a_check_a_corner_does_not_make_is_absent_there(self) -> None:
        script = HEAD + 'if real("a") <= 1.0: check("x", 1.0, ">", 0.0)\nshow(Box(1, 1, 1))\n'
        found = checks(fitted(script, row("a", 1.0, 0.1))["tolerance"])["x"]
        self.assertEqual((found["middle"], found["absent_at"], found["holds"]), (True, [{"a": 1.1}], False))

    def test_an_overlap_only_a_corner_has_is_listed_and_does_not_hold(self) -> None:
        script = HEAD + 'show(("a", Box(2, 2, 2)), ("b", Pos(real("x"), 0, 0) * Box(2, 2, 2)))\n'
        found = checks(fitted(script, row("x", 2.1, 0.2))["tolerance"])["parts_apart:a:b"]
        self.assertEqual((found["middle"], found["holds"], found["fails_at"], found["absent_at"]),
                         (None, False, [{"x": 1.9}], [{"x": 2.3}]))

    def test_a_ranged_name_only_a_corner_reads_means_nothing_holds(self) -> None:
        script = HEAD + 'if real("a") > 1.0: real("b")\ncheck("x", 1.0, ">", 0.0)\nshow(Box(1, 1, 1))\n'
        fit = fitted(script, row("a", 1.0, 0.1), row("b", 2.0, 0.2))["tolerance"]
        self.assertEqual((fit["unvaried"], [v["name"] for v in fit["varied"]]), (["b"], ["a"]))
        self.assertEqual((checks(fit)["x"]["holds"], checks(fit)["x"]["fails_total"]), (False, 0))


class FreshEachCorner(unittest.TestCase):
    def test_checks_reads_and_the_scripts_names_start_again(self) -> None:
        script = HEAD + """
assert "seen" not in globals()
seen = True
d = real("a")
check("x", d, ">", 0.0)
show(Box(1, 1, 1))
"""
        fit = fitted(script, row("a", 1.0, 0.1))["tolerance"]
        self.assertEqual((fit["not_built"], fit["built"], checks(fit)["x"]["rests_on"]), ([], 2, ["a"]))

    def test_what_a_corner_writes_and_prints_does_not_reach_the_middle_run(self) -> None:
        script = HEAD + """
import os
os.mkdir("mine")
with open("mine/size.txt", "w") as f: f.write(str(real("a")))
os.makedirs("out", exist_ok=True)
with open("out/note.txt", "a") as f: f.write("once ")
print("size", real("a"))
show(Box(1, 1, 1))
"""
        done, out = run(script, facts={"items": [row("a", 1.0, 0.1)]}, sim=json.dumps(ASKED))
        assert done.returncode == 0, done.stderr
        self.assertEqual(json.loads((out / "report.json").read_text())["tolerance"]["built"], 2)
        self.assertEqual(((out.parent / "mine/size.txt").read_text(), (out / "note.txt").read_text(), done.stdout),
                         ("1.0", "once ", "size 1.0\n"))
        self.assertEqual(sorted(p.name for p in out.parent.iterdir()),
                         ["facts.json", "mine", "out", "print.json", "sim.json"])

    def test_a_corner_reads_the_benchs_own_model_files(self) -> None:
        script = HEAD + """
from ashley_cad import existing
riser = existing(7)
x = riser.bounding_box().max.X + real("a")
show(("riser", riser), ("block", Pos(x, 0, 0) * Box(1, 1, 1)))
"""
        fit = fitted(script, row("a", 5.0, 0.1), models={7: "idler_riser.STL"})["tolerance"]
        self.assertEqual((fit["not_built"], fit["built"]), ([], 2))


class Limits(unittest.TestCase):
    def test_a_cap_or_budget_over_the_images_is_refused(self) -> None:
        for wrong in ({"max_corners": 257}, {"budget_s": 41}, {"max_corners": 0}):
            done, _ = run(SLEEVE, facts=SHAFT, sim=json.dumps({**ASKED, **wrong}))
            self.assertIn(f"sim.json: {next(iter(wrong))} is a whole number", done.stderr)


if __name__ == "__main__":
    unittest.main()
