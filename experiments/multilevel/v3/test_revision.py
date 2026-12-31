"""v3 regression checks. Run in this directory with the project interpreter."""

import base64
import gzip
import hashlib
import io
import json
import unittest

from assembly import measure, shapes
from compare import pairs, write
from rig import HERE, LIB, V
from run import dynamic
from supplemental import cases


def read(name):
    return json.loads((HERE / name).read_text())


class Revision(unittest.TestCase):
    def test_frozen_methods(self):
        for filename in ("sweep.py", "run.py"):
            self.assertEqual(
                (HERE / filename).read_bytes(),
                (HERE.parent / "v2" / filename).read_bytes(),
            )
        for filename, digest in read("checks.json")["meta"]["sha256"].items():
            self.assertEqual(
                hashlib.sha256((HERE / filename).read_bytes()).hexdigest(),
                digest,
                filename,
            )
        review = json.loads((LIB / "review-v3.json").read_text())
        self.assertEqual(V["status"], "provisional")
        self.assertEqual([v["id"] for v in review], [f"S{i}" for i in range(15, 20)])
        self.assertTrue(all(v["status"] == "provisional" for v in review))

    def test_fit_and_visual_geometry(self):
        data = read("assembly.json")
        for fit in data["fits"]:
            h = fit["drop"]
            self.assertEqual(fit, measure(h))
            self.assertTrue(all(v > 0 for v in fit["clearanceMM"].values()))
            self.assertEqual(data["solids"][str(h)], shapes("gl250", h))
        for id, parts in data["liners"].items():
            self.assertEqual(parts, [s for s in shapes(id, 0) if ".liner" in s["name"]])
            self.assertEqual(len(parts), 4)
        for old, new in zip(read("../v2/sweep.json"), read("sweep.json"), strict=True):
            self.assertFalse(new["conflicts"])
            for k in ("id", "poses", "turnPoses", "drop"):
                self.assertEqual(old[k], new[k])

    def test_paired_changes(self):
        records = list(pairs())
        self.assertEqual(len(records), 63)
        out = io.StringIO()
        write(out)
        self.assertEqual(out.getvalue(), (HERE / "comparison.csv").read_text())
        for i, old, r in records:
            if r["block"]:
                self.assertEqual(old["stop"], "jam")
            elif r["gust"]:
                self.assertIn(old["stop"], ("tip", "placement"))
            elif not r["drop"]:
                self.assertEqual(old["stop"], "lost")
            else:
                self.assertTrue(old["passed"])
            self.verify_run(r)

    def verify_run(self, r):
        if r["block"]:
            self.assertEqual(r["stop"], "jam")
            self.assertIn("obstacle", r["events"][0]["pair"])
            self.assertEqual(r["events"][-1]["pair"], "L" + str(r["block"]))
            return
        self.assertEqual(r["stop"], "end")
        self.assertTrue(all(c[-1] for c in r["checks"]))
        if not r["restart"]:
            self.assertEqual([c[0] for c in r["checks"]], ["H12", "H23", "L3"])
        self.assertLess(r["peak"][0], 10)
        self.assertLess(r["peak"][1], 5)
        if r["gust"]:
            self.assertFalse(r["passed"])
            contacts = [e["pair"] for e in r["events"]]
            self.assertTrue(any(".liner" in c for c in contacts))
            self.assertTrue(any(".guide" in c for c in contacts))
            self.assertTrue(all(".liner" in c or ".guide" in c for c in contacts))
        else:
            self.assertTrue(r["passed"])

    def test_extra_and_replays(self):
        extra = read("extra.json")
        self.assertEqual(len(extra["runs"]), 15)
        for opts, r in zip(cases(), extra["runs"], strict=True):
            self.assertEqual(r["drop"], 0)
            for k, v in opts.items():
                self.assertEqual(v, r[k])
            self.verify_run(r)
        for r, t in zip(
            read("checks.json")["runs"] + extra["runs"],
            read("traces.json") + extra["traces"],
            strict=True,
        ):
            rows = json.loads(gzip.decompress(base64.b64decode(t)))
            ticks = {row[0] for row in rows}
            self.assertEqual(rows[-1][0], round(r["duration"] * 10000))
            self.assertTrue(all(round(e["time"] * 10000) in ticks for e in r["events"]))
            self.assertTrue(all(a[0] < b[0] for a, b in zip(rows, rows[1:])))
            # Detect disengagement even during a blocked stroke.
            for j in (3, 8, 13):
                maximum = max(
                    abs(row[k] - (0 if k == j else row[k - 1]))
                    for row in rows
                    for k in range(j, j + 3)
                )
                self.assertLess(maximum / 100, V["fork"]["length"])

    def test_solver_live(self):
        for opts in ({}, {"block": 2, "drop": 8}, {"id": "gl100", "gust": True}):
            self.verify_run(dynamic(**opts))


if __name__ == "__main__":
    unittest.main()
