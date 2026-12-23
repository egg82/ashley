"""Tests of the motion sweep `ashley_cad.show` runs for each `motion(...)` a script declares, in the CAD image as
test_ashley_cad.py's are. Motions are swept only in a motion run, one given a `sim.json` of that profile."""

import json
import unittest

from test_ashley_cad import run

ASKED = {"profile": "motion", "max_steps": 1440, "budget_s": 40}
"""A `sim.json` at the image's ceiling."""
SIM = json.dumps(ASKED)
HEAD = "from build123d import Box, Pos, Rot\nfrom ashley_cad import motion, show, study\n"

FLAP = HEAD + """
flap = Pos(0, 10, 1) * Box(10, 20, 2)
post = Pos(0, 0, 15) * Box(4, 4, 4)
motion("open", ["flap"], lambda t: Rot(X=180 * t), steps=18)
show(("flap", flap), ("post", post))
"""
"""A flap hinged on the X axis swinging half a turn under a post: clear at both ends, through the post on the way."""

SLIDE = HEAD + """
block, wall = Box(10, 10, 10), Pos({wall}, 0, 0) * Box(2, 10, 10)
motion("push", ["block"], lambda x: Pos(x, 0, 0), steps=4, span=(0, 8))
show(("block", block), ("wall", wall))
"""


def report_of(script: str, sim: str | None = SIM, **given: object) -> dict:
    done, out = run(script, sim=sim, **given)
    assert done.returncode == 0, done.stderr
    return json.loads((out / "report.json").read_text())


def entries(script: str, sim: str | None = SIM) -> list[dict]:
    return report_of(script, sim)["motion"]["motions"]


def motion_checks(report: dict) -> list[dict]:
    return [c for c in report["checks"] if c["name"].startswith("motion_")]


class MidWay(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.report = report_of(FLAP)
        cls.entry = cls.report["motion"]["motions"][0]

    def test_a_clash_only_on_the_way_is_found_with_both_ends_clear(self) -> None:
        self.assertEqual(self.report["overlaps"], [])
        [hit] = self.entry["overlaps"]
        self.assertEqual((hit["a"], hit["b"], hit["drawn_volume_mm3"]), ("flap", "post", 0.0))
        self.assertTrue(0.3 < hit["first"] <= 0.5 <= hit["last"] < 0.7, hit)
        self.assertTrue(hit["first"] <= hit["at"] <= hit["last"], hit)
        self.assertGreaterEqual(hit["volume_mm3"], 31.9)
        self.assertIsNone(self.entry["clearance"])

    def test_the_largest_overlap_is_a_failed_check(self) -> None:
        [check] = motion_checks(self.report)
        self.assertEqual((check["name"], check["op"], check["target"], check["tolerance"], check["rests_on"]),
                         ("motion_overlap:open", "==", 0.0, 0.0, []))
        self.assertEqual(check["actual"], self.entry["overlaps"][0]["volume_mm3"])

    def test_the_largest_step_bounds_the_arc_of_the_furthest_corner(self) -> None:
        self.assertEqual((self.entry["steps"], self.entry["span"]), (18, [0.0, 1.0]))
        self.assertAlmostEqual(self.entry["largest_step_deg"], 10.0, places=3)
        self.assertAlmostEqual(self.entry["largest_step_mm"], 3.5036, places=3)


class Clearance(unittest.TestCase):
    def test_a_pair_that_never_touches_gives_its_smallest_gap_and_where(self) -> None:
        report = report_of(SLIDE.format(wall=15.5))
        entry = report["motion"]["motions"][0]
        self.assertEqual(entry["overlaps"], [])
        self.assertEqual(entry["clearance"], {"a": "block", "b": "wall", "mm": 1.5, "at": 8.0})
        self.assertIsNone(entry["clearance_skipped"])
        self.assertEqual((entry["largest_step_mm"], entry["largest_step_deg"]), (2.0, 0.0))
        self.assertEqual([c["actual"] for c in motion_checks(report)], [0.0])

    def test_faces_that_only_touch_are_no_overlap_and_a_clearance_of_zero(self) -> None:
        entry = entries(SLIDE.format(wall=14))[0]
        self.assertEqual((entry["overlaps"], entry["clearance"]["mm"], entry["clearance"]["at"]), ([], 0.0, 8.0))

    def test_the_smallest_gap_is_over_every_pair_that_never_overlaps(self) -> None:
        script = SLIDE.format(wall=15.5).replace('show(', 'show(("far", Pos(0, 30, 0) * Box(2, 2, 2)), ')
        self.assertEqual(entries(script)[0]["clearance"]["b"], "wall")


class Pairs(unittest.TestCase):
    def test_each_part_takes_its_own_location_and_a_motion_leaves_the_others_as_drawn(self) -> None:
        script = HEAD + """
a, b = Box(4, 4, 4), Pos(10, 0, 0) * Box(4, 4, 4)
motion("meet", ["a", "b"], lambda t: {"a": Pos(4 * t, 0, 0), "b": Pos(-4 * t, 0, 0)}, steps=2)
motion("leave", ["a"], lambda t: Pos(-4 * t, 0, 0), steps=2)
show(("a", a), ("b", b))
"""
        meet, leave = entries(script)
        self.assertEqual([(o["first"], o["last"]) for o in meet["overlaps"]], [(1.0, 1.0)])
        self.assertEqual((leave["overlaps"], leave["clearance"]["mm"], leave["clearance"]["at"]), ([], 6.0, 0.0))

    def test_a_pair_overlapping_as_drawn_is_one_entry_beside_its_drawn_volume(self) -> None:
        script = HEAD + """
pin, sleeve = Box(10, 2, 2), Box(4, 4, 4)
motion("turn", ["pin"], lambda t: Rot(X=90 * t), steps=6)
show(("sleeve", sleeve), ("pin", pin))
"""
        [hit] = entries(script)[0]["overlaps"]
        self.assertEqual((hit["a"], hit["b"], hit["first"], hit["last"]), ("sleeve", "pin", 0.0, 1.0))
        self.assertAlmostEqual(hit["drawn_volume_mm3"], 16.0, places=6)
        self.assertGreaterEqual(hit["volume_mm3"], hit["drawn_volume_mm3"] - 1e-6)

    def test_parts_that_move_as_one_piece_are_not_compared_with_each_other(self) -> None:
        script = HEAD + """
lid, knob, base = Box(10, 10, 2), Box(2, 2, 4), Pos(0, 0, -10) * Box(10, 10, 2)
motion("lift", ["lid", "knob"], lambda t: Pos(0, 0, 5 * t), steps=2)
show(("lid", lid), ("knob", knob), ("base", base))
"""
        entry = entries(script)[0]
        self.assertEqual(entry["overlaps"], [])
        self.assertEqual({entry["clearance"]["a"], entry["clearance"]["b"]}, {"knob", "base"})

    def test_with_nothing_to_move_against_there_is_no_answer_and_no_check(self) -> None:
        script = HEAD + 'motion("spin", ["a"], lambda t: Rot(Z=90 * t), steps=2)\nshow(("a", Box(4, 4, 4)))'
        report = report_of(script)
        [entry] = report["motion"]["motions"]
        self.assertEqual(entry["skip_reason"], "nothing_to_hit")
        self.assertEqual(set(entry), {"name", "parts", "skip_reason", "detail"})
        self.assertEqual(motion_checks(report), [])

    def test_every_part_is_compared_past_the_number_show_compares(self) -> None:
        script = HEAD + """
row = [(f"p{i}", Pos(0, 10 * i, 0) * Box(2, 2, 2)) for i in range(10)]
motion("reach", ["m"], lambda t: Pos(20 * (1 - t), 0, 0), steps=2)
show(*row, ("m", Pos(0, 90, 0) * Box(2, 2, 2)))
"""
        self.assertEqual([(o["a"], o["b"]) for o in entries(script)[0]["overlaps"]], [("p9", "m")])

    def test_a_check_beside_a_reference_part_rests_on_its_form(self) -> None:
        facts = {"items": [{"name": "strap_kind", "kind": "choice", "value": "flat", "source": "guessed"}]}
        script = SLIDE.format(wall=15.5).replace('("wall", wall)', '("wall", wall, "reference", "strap_kind")')
        [check] = motion_checks(report_of(script, facts=facts))
        self.assertEqual(check["rests_on"], ["strap_kind"])


class Budget(unittest.TestCase):
    SLOW = """
import ashley_motion
later, clock, real = [0.0], ashley_motion.time.monotonic, ashley_motion.{name}
def slow(*args):
    later[0] += 100.0
    return real(*args)
ashley_motion.time.monotonic = lambda: clock() + later[0]
ashley_motion.{name} = slow
"""

    def test_a_sweep_that_runs_out_reports_no_part_of_itself(self) -> None:
        second = FLAP.replace("show((", 'motion("again", ["flap"], lambda t: Rot(X=10 * t), steps=1)\nshow((')
        report = report_of(self.SLOW.format(name="_boxes_meet") + second)
        first, again = report["motion"]["motions"]
        for entry in (first, again):
            self.assertEqual(entry["skip_reason"], "over_time")
            self.assertEqual(set(entry), {"name", "parts", "skip_reason", "detail"})
        self.assertIn("1 of 19 positions", first["detail"])
        self.assertEqual(motion_checks(report), [])

    def test_a_clearance_that_runs_out_says_so_and_every_motion_is_still_swept(self) -> None:
        script = SLIDE.format(wall=15.5).replace("show((", 'motion("back", ["block"], lambda x: Pos(-x, 0, 0), steps=1)\nshow((')
        report = report_of(self.SLOW.format(name="_box_gap") + script)
        for entry in report["motion"]["motions"]:
            self.assertEqual((entry["skip_reason"], entry["clearance"], entry["clearance_skipped"]),
                             (None, None, "over_time"))
        self.assertEqual(len(motion_checks(report)), 2)

    def test_more_steps_than_the_run_allows_is_not_swept(self) -> None:
        [entry] = entries(FLAP, sim=json.dumps({**ASKED, "max_steps": 17}))
        self.assertEqual(entry["skip_reason"], "too_many_steps")
        self.assertIsNone(entries(FLAP, sim=json.dumps({**ASKED, "max_steps": 18}))[0]["skip_reason"])


class OtherRuns(unittest.TestCase):
    UNCALLED = HEAD + 'motion("spin", ["a"], lambda t: 1 / 0, steps=2)\nshow(("a", Box(4, 4, 4)))'

    def test_a_design_or_fea_run_lists_each_motion_and_moves_nothing(self) -> None:
        for sim in (None, json.dumps({"profile": "fea", "max_nodes": 6000, "budget_s": 40})):
            report = report_of(self.UNCALLED, sim=sim)
            [entry] = report["motion"]["motions"]
            self.assertEqual((entry["name"], entry["parts"], entry["skip_reason"]), ("spin", ["a"], "not_asked"))
            self.assertEqual(set(entry), {"name", "parts", "skip_reason", "detail"})
            self.assertEqual(motion_checks(report), [])

    def test_a_motion_run_lists_each_study_and_solves_none(self) -> None:
        script = HEAD + """
a = Box(20, 4, 4)
study("a", "PLA", {"w": a.faces()[0]}, {"f": (a.faces()[1], (0, 0, -1))})
show(("a", a))
"""
        [entry] = report_of(script)["fea"]["studies"]
        self.assertEqual(entry["skip_reason"], "not_asked")
        self.assertIn("no weak-points study", entry["detail"])

    def test_a_script_with_no_motion_has_the_same_report_in_a_motion_run(self) -> None:
        script = "from build123d import Box\nfrom ashley_cad import show\nshow(Box(5, 5, 5))"
        (plain, out), (asked, sim_out) = run(script), run(script, sim=SIM)
        self.assertEqual((plain.returncode, asked.returncode), (0, 0), plain.stderr + asked.stderr)
        self.assertEqual((out / "report.json").read_bytes(), (sim_out / "report.json").read_bytes())
        self.assertNotIn("motion", json.loads((out / "report.json").read_text()))


class Refused(unittest.TestCase):
    def fails(self, script: str, says: str) -> None:
        done, out = run(HEAD + script, sim=SIM)
        self.assertNotEqual(done.returncode, 0, script)
        self.assertIn(says, done.stderr)
        self.assertFalse((out / "report.json").exists())

    def test_a_motion_that_cannot_be_what_it_says_fails_the_run(self) -> None:
        self.fails('motion("m", ["a"], lambda t: Pos(0, 0, t), steps=0)', "steps is a whole number")
        self.fails('motion("m", ["a"], lambda t: Pos(0, 0, t), steps=2, span=(1, 1))', "span is two different")
        self.fails('motion("m", "a", lambda t: Pos(0, 0, t), steps=2)', "parts is a list")
        self.fails('motion("m", ["a"], lambda t: Pos(0, 0, t), steps=2)\n' * 2, "already used")
        self.fails('motion("m", ["b"], lambda t: Pos(0, 0, t), steps=2)\nshow(("a", Box(1, 1, 1)))', "was not given")
        two = 'show(("a", Box(1, 1, 1)), ("b", Box(1, 1, 1)))'
        self.fails('motion("m", ["a"], lambda t: t, steps=2)\n' + two, "gives a Location")
        self.fails('motion("m", ["a", "b"], lambda t: {"a": Pos(0, 0, t)}, steps=2)\n' + two, "gives a Location")

    def test_anything_but_two_limits_within_the_ceiling_is_refused(self) -> None:
        refused = []
        for key, most in (("max_steps", 1440), ("budget_s", 40)):
            says = f"{key} is a whole number from 1 to {most}"
            refused += [(json.dumps({**ASKED, key: v}), says) for v in (0, 1.5, True, "10", None, most + 1)]
            refused.append((json.dumps({k: v for k, v in ASKED.items() if k != key}), says))
        script = f"""
from pathlib import Path
import ashley_cad, ashley_motion
for sim, says in {refused!r}:
    Path("sim.json").write_text(sim)
    try:
        ashley_cad.limits()
    except ValueError as e:
        assert "sim.json" in str(e) and says in str(e), (sim, str(e))
    else:
        raise AssertionError(f"taken: {{sim}}")
Path("sim.json").write_text({SIM!r})
assert ashley_cad.limits() == ashley_motion.MotionLimits(1440, 40)
"""
        done, _ = run(script)
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
