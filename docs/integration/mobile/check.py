"""Check the single fictional example and corrupted copies in memory. No I/O except the fixture."""

import json
import unittest
from copy import deepcopy
from hashlib import sha256
from pathlib import Path


class Example(unittest.TestCase):
    data = json.loads(
        Path(__file__).with_name("example.json").read_text(encoding="utf-8")
    )

    def check(self, doc):
        payload, receipts = doc["payload"], doc["receipts"]
        expected = doc["order"]
        self.assertEqual(doc["scope"], "fictional-offline-example")
        self.assertEqual(payload["versions"], doc["versions"])
        self.assertTrue(expected.items() <= payload.items())
        physical = "reserved docked identified seated accepted completed released returned".split()
        upload = "queued sent committed".split()
        states = [event["state"] for event in doc["events"]]
        self.assertEqual([s for s in states if s not in upload], physical)
        self.assertEqual([s for s in states if s in upload], upload)
        self.assertLess(states.index("completed"), states.index("queued"))
        evidence = {}
        for n, e in enumerate(doc["events"], 1):
            state = e["state"]
            self.assertEqual(e["seq"], n)
            self.assertEqual(
                e["action_id"], "A02" if state == "returned" else expected["action_id"]
            )
            if state in {"accepted", "completed", "released"}:
                self.assertEqual(e["source"], expected["device_id"])
            if state in {"docked", "identified", "seated", "returned"}:
                self.assertEqual(e["source"], expected["mobile_id"])
            r = evidence[state] = receipts[e["receipt_ref"]]
            for k in (expected.keys() | {"run_id"}) & r.keys():
                self.assertEqual(r[k], payload[k])
        reserved = evidence["reserved"]
        self.assertTrue(reserved["channel_locked"] and reserved["device_ready"])
        docked = evidence["docked"]
        self.assertTrue(
            docked["brake_locked"] and docked["frame"] and docked["calibration"]
        )
        self.assertEqual(
            docked["site"],
            f'{doc["versions"]["map"].split("/")[0]}/{expected["device_id"]}/dock',
        )
        self.assertEqual(docked["marker"], expected["device_id"] + "-front")
        self.assertEqual(evidence["seated"]["location"], reserved["free"])
        self.assertEqual(reserved["free"], expected["device_id"] + "/in")
        for state in ["identified", "returned"]:
            self.assertTrue(evidence[state]["frame"])
            for k in ["rack_id", "well", "container_id"]:
                self.assertEqual(evidence[state][k], expected[k])
        for state in ["seated", "returned"]:
            for k in ["carrier_id", "rack_id"]:
                self.assertEqual(evidence[state][k], expected[k])
            self.assertTrue(
                evidence[state]["supported"] and evidence[state]["gripper_clear"]
            )
        for k in ["job_id", "action_id", "rack_id"]:
            self.assertEqual(evidence["accepted"][k], expected[k])
        for state in ["accepted", "completed", "released"]:
            self.assertEqual(evidence[state].get("run_id"), payload["run_id"])
        self.assertFalse(evidence["completed"]["release"])
        self.assertTrue(
            evidence["released"]["release"] and evidence["released"]["entry_clear"]
        )
        self.assertEqual(evidence["returned"]["parent"], expected["action_id"])
        self.assertTrue(evidence["returned"]["device_seat_empty"])
        self.assertEqual(
            evidence["returned"]["location"], evidence["reserved"]["return_reserved"]
        )
        self.assertEqual(payload["raw_ref"], evidence["completed"]["raw_ref"])
        raw = doc["files"][payload["raw_ref"]]["utf8"]
        self.assertEqual(sha256(raw.encode()).hexdigest(), payload["raw_sha256"])
        self.assertTrue(json.loads(raw).items() <= payload.items())
        for ref in payload["evidence_refs"]:
            self.assertIn(ref, receipts)
        keys = ["job_id", "action_id", "device_id", "run_id", "container_id", "version"]
        key = "SIM/" + "/".join(str(payload[k]) for k in keys)
        digest = sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        for state in upload:
            self.assertEqual(evidence[state]["key"], key)
            self.assertEqual(evidence[state]["sha256"], digest)
        self.assertEqual(
            doc["events"][states.index("committed")]["source"],
            evidence["queued"]["destination"],
        )
        self.assertTrue(
            evidence["committed"]["persisted"] and evidence["committed"]["record_id"]
        )

    def test_example(self):
        self.check(self.data)

    def test_external_receipt_cannot_release_rack(self):
        doc = deepcopy(self.data)
        events = doc["events"]
        events[7:] = events[9:] + events[7:9]
        for now, original in zip(events, self.data["events"]):
            for k in ("seq", "at", "received_at"):
                now[k] = original[k]
        self.check(doc)
        del events[-2:]
        with self.assertRaises(AssertionError):
            self.check(doc)

    def test_reject_inconsistent_copy(self):
        for fault in (
            "duplicate_run",
            "wrong_item",
            "locked",
            "missing_ack",
            "altered_payload",
            "wrong_dock",
            "wrong_seat",
            "missing_run",
        ):
            with self.subTest(fault=fault), self.assertRaises(AssertionError):
                doc = deepcopy(self.data)
                if fault == "duplicate_run":
                    doc["events"].insert(5, doc["events"][4])
                elif fault == "wrong_item":
                    doc["receipts"]["p2"]["container_id"] = "T18"
                elif fault == "locked":
                    doc["receipts"]["p7"]["release"] = False
                elif fault == "missing_ack":
                    doc["events"].pop()
                elif fault == "wrong_dock":
                    doc["receipts"]["p1"]["marker"] = "D02-front"
                elif fault == "wrong_seat":
                    doc["receipts"]["p3"]["location"] = "D01/out"
                elif fault == "missing_run":
                    del doc["receipts"]["p4"]["run_id"]
                else:
                    doc["payload"]["value"] = 0
                self.check(doc)


if __name__ == "__main__":
    unittest.main()
