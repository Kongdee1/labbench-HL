"""Run from v2 with the repository Python interpreter (unittest)."""

import base64
import gzip
import hashlib
import json
import unittest
import mujoco as mj
from rig import HERE, LIB, rig
from run import dynamic
from collect import cases

record = json.loads((HERE / "checks.json").read_text())
results = record["runs"]


class ContactRegression(unittest.TestCase):
    def test_inventory_and_hashes(self):
        for path, digest in record["meta"]["sha256"].items():
            self.assertEqual(
                hashlib.sha256((HERE / path).read_bytes()).hexdigest(), digest, path
            )
        ids = set()
        for group in ["parts", "instruments"]:
            ids.update(json.loads((LIB / group / "v1.json").read_text()))
        for issue in json.loads((LIB / "review-v2.json").read_text()):
            self.assertLessEqual(set(issue["ids"]), ids)
            self.assertTrue((LIB.parent / issue["evidence"]).exists())

    def test_internal_envelope_conflicts(self):
        # Normal motion excludes the attached solids and telescoping internals.
        for drop in [0, 8]:
            m = rig("gl250", drop)
            d = mj.MjData(m)
            mj.mj_forward(m, d)
            for i in range(1, 4):
                for a, b, depth in [
                    ("hub", "cross", 2.5 + drop),
                    ("tine2.1", "tine3.1", 5.55),
                ]:
                    ga, gb = (m.geom(f"L{i}.{k}").id for k in [a, b])
                    self.assertAlmostEqual(
                        mj.mj_geomDistance(m, d, ga, gb, 0.1, None) * 1000,
                        -depth,
                        places=4,
                    )

    def test_geometry(self):
        scans = json.loads((HERE / "sweep.json").read_text())
        self.assertEqual(len(scans), 6)
        for s in scans:
            self.assertGreater(s["turnPoses"], 0)
            self.assertEqual(len(s["conflicts"]), 0 if s["drop"] else 3)
            for pair, v in s["conflicts"].items():
                self.assertIn("hub / tray.foot", pair)
                self.assertAlmostEqual(v["peak"], 4, places=2)
                self.assertGreater(v["turnPeak"], 0.9)

    def test_all_recorded_trajectories(self):
        traces = json.loads((HERE / "traces.json").read_text())
        self.assertEqual(len(traces), 63)
        for options, result, packed in zip(cases(), results, traces, strict=True):
            for k, v in options.items():
                self.assertEqual(result[k], v)
            rows = json.loads(gzip.decompress(base64.b64decode(packed)))
            self.assertEqual(len(rows[0]), 36)
            self.assertTrue(all(a[0] < b[0] for a, b in zip(rows, rows[1:])))
            self.assertEqual(rows[-1][0], round(result["duration"] * 10000))
            ticks = {r[0] for r in rows}
            for e in result["events"]:
                self.assertIn(round(e["time"] * 10000), ticks)
            if result["block"]:
                self.assertEqual(result["stop"], "jam")
                self.assertGreater(result["peak"][3], 5)
                self.assertIn("obstacle", result["events"][0]["pair"])
            elif result["gust"]:
                self.assertGreater(result["peak"][0], 10)
                self.assertFalse(result["passed"])
            elif result["drop"]:
                self.assertTrue(result["passed"])
                self.assertEqual([c[0] for c in result["checks"]], ["H12", "H23", "L3"])
                self.assertTrue(all(c[3] for c in result["checks"]))
                self.assertGreater(result["turnSamples"], 0)
            else:
                self.assertEqual(result["stop"], "lost")
                self.assertIn("hub / tray.foot", result["events"][0]["pair"])

    def test_live_reference(self):
        # Solver regression independent of archived trajectory playback.
        a = dynamic(f=4, id="gl250")
        self.assertEqual(a["stop"], "lost")
        self.assertIn("L1.hub", a["events"][0]["pair"])
        b = dynamic(f=4, id="gl250", drop=8)
        self.assertTrue(b["passed"])
        self.assertTrue(dynamic(f=4, id="gl250", drop=8, block=1)["stop"] == "jam")


if __name__ == "__main__":
    unittest.main()
