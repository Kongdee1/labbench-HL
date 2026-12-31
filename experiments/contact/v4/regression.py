"""Optional CAD regression suite. Run with python -m experiments.contact.v4.regression."""

import unittest
from .assembly import Cell, SLACK, OPEN, placed
from .verify import crowding
from .view import clip


def gap(c, a, b, **kw):
    poses = c.transforms(**kw)
    shapes = {
        p.name: placed(p.shape, poses[p.group]) for p in c.parts if p.name in (a, b)
    }
    return shapes[a].distance(shapes[b])


class Review(unittest.TestCase):
    def test_hook_meets_only_external_tab(self):
        for n in ("ep15", "ep20"):
            c = Cell(n)
            for angle in (0, 35, 80, 110):
                for name, play in (("under_lip", SLACK), ("press_top", -SLACK)):
                    self.assertAlmostEqual(
                        gap(c, name, "tab", angle=angle, play=play), 0, places=5
                    )
                    self.assertGreater(
                        gap(c, name, "keep_liner", angle=angle, play=play), 2
                    )
                    self.assertGreater(
                        gap(c, name, "tab", angle=angle, approach=OPEN), 2
                    )
                    self.assertGreater(
                        gap(c, name, "keep_mouth", angle=angle, play=play), 2
                    )
            self.assertFalse(crowding(c, dict(approach=OPEN)))

    def test_claws_and_axial_limits(self):
        for n in ("c15", "c50"):
            c = Cell(n)
            for s in ("1", "-1"):
                finger = "V_insert" + s
                self.assertAlmostEqual(
                    gap(c, finger, "thread_skirt", angle=153, rise=4), 0, places=5
                )
                self.assertGreater(gap(c, finger, "thread_skirt", spread=3), 2)
                self.assertGreater(gap(c, finger, "keep_liner", angle=153, rise=4), 1)
            self.assertAlmostEqual(gap(c, "guide", "limit_low"), 0)
            self.assertAlmostEqual(gap(c, "guide", "limit_high", rise=12), 0)
            self.assertTrue(crowding(c, dict(rise=13)))
            self.assertGreater(gap(c, "thread_skirt", "keep_mouth", **clip(c)[-1]), 10)

    def test_reverse_connects_to_forward(self):
        for n in ("ep15", "c50", "p96"):
            c = Cell(n)
            self.assertEqual(clip(c)[-1], clip(c, True)[0])
            self.assertEqual(clip(c)[0], clip(c, True)[-1])


if __name__ == "__main__":
    unittest.main()
