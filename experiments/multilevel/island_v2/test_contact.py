"""Regression tests for the actual solver, including three negative controls."""

from copy import deepcopy
import json
import unittest
from unittest.mock import patch

import mujoco as mj
import numpy as np

from model import ARM, HERE, L, LIB, build
from run import plans, solve


class ContactTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.job = next(q for q in plans() if q["id"] == "gl500" and q["f"] == 4)

    def test_no_hidden_support_or_payload_drive(self):
        m = build(self.job, 0.15, 0.001)
        self.assertEqual((m.nu, m.neq, m.nmocap, m.nq), (10, 0, 0, 24))
        np.testing.assert_equal(m.actuator_trnid[:, 0], np.arange(10))
        self.assertTrue(m.actuator_forcelimited.all())
        for body, kg in [("carrier", 0.18), ("bottle", 0.678)]:
            k = m.body(body).id
            self.assertEqual(m.jnt_type[m.body_jntadr[k]], mj.mjtJoint.mjJNT_FREE)
            self.assertEqual(m.body_gravcomp[k], 0)
            self.assertAlmostEqual(m.body_mass[k], kg)
        for geom in ("toeL", "toeR", "stemL", "stemR"):
            self.assertEqual(m.geom(geom).friction[0], 0.15)
            self.assertGreater(m.geom(geom).priority[0], m.geom("plate").priority[0])

    def test_low_friction_whole_order(self):
        r, _ = solve(self.job, 0.15, 0.001)
        self.assertTrue(r["passed"], r["first"])
        rows = json.loads((HERE / "checks.json").read_text())["runs"]
        previous = next(s for s in rows if all(r[k] == s[k] for k in ("id", "f", "mu", "dt")))
        for key in ["peakHook", "maxTilt", "minHook", "finalError", "towerGap", "nozzleGap"]:
            self.assertAlmostEqual(r[key], previous[key], delta=0.001)
        self.assertLess(r["speed"]["verticalMMs"], ARM["verticalSpeed"])

    def test_open_hooks_cannot_lift(self):
        job = deepcopy(self.job)
        for piece in job["pieces"]:
            for target in ("start", "end"):
                piece[target][4:6] = [ARM["openHalf"]] * 2
        r, _ = solve(job, 0.15, 0.001)
        self.assertFalse(r["passed"])
        self.assertIn("双侧失托", r["failures"])
        self.assertIn("未提到位", r["failures"])
        self.assertEqual(r["transfer"][0]["minHook"], 0)

    def test_old_tower_intersects_new_carrier(self):
        # Move only the tower envelope. This is a counterfactual geometry test,
        # not a rerun of the old kinematic arm or its service sequence.
        old = json.loads((LIB / "assemblies/island-b-v1.json").read_text())["layout"]
        tower = next(o for o in old["obstacles"] if o["name"] == "B.tower")
        obstacles = [tower if o["name"] == "B.tower" else o for o in L["obstacles"]]
        with patch.dict(L, obstacles=obstacles):
            result, _ = solve(self.job, 0.15, 0.001)
        self.assertFalse(result["passed"])
        self.assertIn("供液塔间隙", result["failures"])
        hit = result["collisions"][0]
        self.assertEqual(set(hit["pair"].split(" / ")), {"B.tower", "insert2_-1"})
        self.assertGreater(hit["overlap"], 0)
        print("Tower-only substitution, first contact", hit)

    def test_stop_before_dosing(self):
        probe, _ = solve(self.job, 0.15, 0.001, obstacle=True)
        hit = probe["contacts"][0]
        self.assertEqual(set(hit["pair"].split(" / ")), {"obstruction", "B"})
        self.assertEqual(hit["t"], probe["end"])
        fill = next(p for p in self.job["pieces"] if p["name"] == "B · 固定供液")
        self.assertLess(hit["t"], fill["t"])


if __name__ == "__main__":
    unittest.main()
