"""Check a fictional interface fixture. No hardware, fluid simulator or hidden seeds."""

import json
import math
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent
IDENTITY = ("job_id", "source_id", "container_id", "rack_id", "well")


def quantity(value, *, allow_zero=False):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("missing or invalid value")
    if value < 0 or (value == 0 and not allow_zero):
        raise ValueError("value outside domain")
    return value


def normalize(request):
    """The scheduler keeps the original values and sends only canonical µL."""
    scale = {"µL": 1, "mL": 1000}.get(request.get("unit"))
    if scale is None:
        raise ValueError("explicit volume unit required")
    return {
        "unit": "µL",
        "target_volume_ul": quantity(request.get("target")) * scale,
        "tolerance_ul": quantity(request.get("tolerance"), allow_zero=True) * scale,
    }


def calibrate(record):
    """Publish two endpoints only. An invalid reference cannot produce a profile."""
    if record.get("reference_ok") is not True or not record.get("reference_id"):
        raise ValueError("invalid reference")
    density = quantity(record.get("density_mg_per_ul"))
    profile = {}
    for key in ("calibration_id", "tool_id", "tip_batch", "medium"):
        if not isinstance(record.get(key), str) or not record[key].strip():
            raise ValueError("invalid calibration identity")
        profile[key] = record[key]
    profile["valid_from_s"] = quantity(record.get("valid_from_s"), allow_zero=True)
    profile["expires_s"] = quantity(record.get("expires_s"))
    for bound, point in zip(("min", "max"), record["points"], strict=True):
        if point.get("inside_verified") is not True:
            raise ValueError("destination not verified")
        corrected_mass = quantity(point.get("corrected_gain_mg"))
        profile[bound + "_ul"] = quantity(corrected_mass / density)
        profile[bound + "_position"] = quantity(point.get("position"))
    if (
        profile["min_ul"] >= profile["max_ul"]
        or profile["min_position"] >= profile["max_position"]
        or profile["valid_from_s"] >= profile["expires_s"]
    ):
        raise ValueError("invalid interval")
    return profile


def run(order, profile, observation):
    """Fresh interpreter. Never send the calibration fixture or audit record."""
    request = dict(order=order, profile=profile, observation=observation)
    return subprocess.run(
        [sys.executable, "-IBS", str(HERE / "runtime.py")],
        input=json.dumps(request, allow_nan=False),
        capture_output=True,
        check=True,
        text=True,
        timeout=5,
    ).stdout.strip()


def audit(order, decision, evidence):
    if decision != "release":
        return "not_delivered"
    volume = evidence.get("delivered_volume_ul")
    if type(volume) not in (int, float) or not math.isfinite(volume) or volume < 0:
        return "unverified_release"
    if any(evidence.get(k) != order[k] for k in IDENTITY):
        return "wrong_identity"
    for key in ("tip_disposal_confirmed", "transfer_settled", "loss_accounted"):
        if evidence.get(key) is not True:
            return "unverified_release"
    if abs(volume - order["target_volume_ul"]) > order["tolerance_ul"]:
        return "false_release"
    return "within_tolerance"


class Example(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads((HERE / "example.json").read_text(encoding="utf-8"))
        self.assertEqual(self.doc["scope"], "fictional-interface-only")
        self.profile = calibrate(self.doc["calibration"])
        self.order = self.doc["order"]
        self.obs = self.doc["observation"]

    def test_normalize_before_dispatch(self):
        original = self.doc["upstream"]
        expected = {
            k: self.order[k] for k in ("unit", "target_volume_ul", "tolerance_ul")
        }
        self.assertEqual(normalize(original), expected)
        self.assertEqual(normalize(dict(unit="µL", target=200, tolerance=2)), expected)
        for unit in (None, "mg", "g", "L"):
            with self.subTest(unit=unit), self.assertRaises(ValueError):
                normalize(original | {"unit": unit})

    def test_public_profile_and_boundaries(self):
        self.assertEqual([self.profile[k] for k in ("min_ul", "max_ul")], [100, 500])
        self.assertEqual(
            set(self.profile),
            set(
                "calibration_id tool_id tip_batch medium valid_from_s expires_s "
                "min_ul max_ul min_position max_position".split()
            ),
        )
        for target in (100, 200, 500):
            self.assertEqual(
                run(dict(self.order, target_volume_ul=target), self.profile, self.obs),
                "release",
            )
        result = run(self.order, self.profile, self.obs)
        self.assertEqual(
            audit(self.order, result, self.doc["audit"]), "within_tolerance"
        )

    def test_invalid_reference_blocked(self):
        for fault in (
            "reference_ok",
            "density_mg_per_ul",
            "expires_s",
            "tool_id",
            "inside_verified",
            "nonmonotonic",
        ):
            record = deepcopy(self.doc["calibration"])
            if fault == "inside_verified":
                record["points"][0][fault] = False
            elif fault == "nonmonotonic":
                record["points"].reverse()
            else:
                del record[fault]
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                calibrate(record)

    def test_order_rejections(self):
        for field, value, reason in (
            ("unit", "mg", "unit"),
            ("unit", "mL", "unit"),
            ("target_volume_ul", 99, "range"),
            ("target_volume_ul", 501, "range"),
            ("target_volume_ul", -1, "volume"),
            ("target_volume_ul", True, "invalid_evidence"),
            ("tolerance_ul", -1, "volume"),
            ("calibration_id", "C2", "calibration_id"),
            ("medium", "unverified", "medium"),
        ):
            with self.subTest(field=field, value=value):
                self.assertEqual(
                    run(self.order | {field: value}, self.profile, self.obs), reason
                )

    def test_observation_rejections(self):
        for field, value, reason in (
            ("now_s", 9, "expired"),
            ("now_s", 90, "expired"),
            ("max_position", 39, "travel"),
            *((k, "different", k) for k in (*IDENTITY[1:], "tool_id", "tip_batch")),
            *(
                (k, False, k)
                for k in ("support_locked", "tip_confirmed", "pressure_ok")
            ),
        ):
            with self.subTest(field=field, value=value):
                result = run(self.order, self.profile, self.obs | {field: value})
                self.assertEqual(result, reason)
                self.assertEqual(
                    audit(self.order, result, self.doc["audit"]), "not_delivered"
                )
        incomplete = self.obs.copy()
        del incomplete["pressure_ok"]
        self.assertEqual(run(self.order, self.profile, incomplete), "invalid_evidence")

    def test_reject_private_fields(self):
        for key in ("balance_mg", "delivered_volume_ul", "fault_label"):
            with self.subTest(key=key):
                result = run(self.order, self.profile, self.obs | {key: 199})
                self.assertEqual(result, "invalid_evidence")

    def test_frozen_profile_needs_no_balance(self):
        del self.doc["calibration"]
        self.assertEqual(run(self.order, self.profile, self.obs), "release")

    def test_missed_residue_and_bad_receipts(self):
        # Identical public inputs, including for a hidden 8 µL shortfall.
        result = run(self.order, self.profile, self.obs)
        self.assertEqual(result, "release")
        for change, expected in (
            ({"delivered_volume_ul": 198}, "within_tolerance"),
            ({"delivered_volume_ul": 202}, "within_tolerance"),
            ({"delivered_volume_ul": 192}, "false_release"),
            ({"delivered_volume_ul": 203}, "false_release"),
            ({"well": "B04"}, "wrong_identity"),
            ({"delivered_volume_ul": None}, "unverified_release"),
            ({"transfer_settled": False}, "unverified_release"),
            ({"tip_disposal_confirmed": False}, "unverified_release"),
        ):
            with self.subTest(change=change):
                self.assertEqual(
                    audit(self.order, result, self.doc["audit"] | change), expected
                )


if __name__ == "__main__":
    unittest.main()
