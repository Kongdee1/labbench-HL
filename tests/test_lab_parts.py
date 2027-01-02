"""The parts library checks itself: marking rules, provenance, no id collisions."""

import csv
import json
from collections import Counter
from pathlib import Path

import pytest

from scripts import library_check as check

ROOT = Path(__file__).resolve().parents[1]
DATA = check.load()
ITEMS = check.items(DATA)


def test_the_library_has_no_open_problems():
    assert check.problems(DATA) == []


def test_every_modified_part_says_what_it_came_from_and_what_it_breaks():
    modified = {k: v for k, v in ITEMS.items() if v["class"] == "改造件"}
    assert len(modified) >= 6
    for key, item in modified.items():
        mod = item["modification"]
        assert mod["base"] in check.known(DATA), key
        assert mod["changed"] and mod["reason"], key
        assert mod["invalidates"] and mod["keeps"], key
        assert item["basis"] == "modified", key


def test_a_modified_part_without_a_record_is_caught():
    broken = json.loads(json.dumps(DATA, ensure_ascii=False))
    broken["parts"]["items"]["titration-cup"].pop("modification")
    assert any("without a modification record" in p for p in check.problems(broken))


def test_a_base_that_is_not_in_the_library_is_caught():
    broken = json.loads(json.dumps(DATA, ensure_ascii=False))
    broken["parts"]["items"]["titration-cup"]["modification"]["base"] = "no-such-part"
    assert any("not in the library" in p for p in check.problems(broken))


def test_an_id_that_collides_with_the_v1_catalog_is_caught():
    broken = json.loads(json.dumps(DATA, ensure_ascii=False))
    broken["parts"]["items"]["ep15"] = dict(broken["parts"]["items"]["carrier-a"])
    assert any("already used in the v1 catalogs" in p for p in check.problems(broken))


def test_simulation_values_name_their_provenance():
    rows = DATA["sim"]["parameters"]
    assert len(rows) >= 40
    assert {r["source"] for r in rows.values()} <= check.SOURCES
    for name, row in rows.items():
        assert row["part"] in check.known(DATA), name
        assert ("value" in row) != ("range" in row), name
    sources = Counter(r["source"] for r in rows.values())
    assert sources["measured"] == 0, "nothing has been measured yet; do not imply otherwise"
    # Derived values now outnumber assumptions, but derived still means computed from other
    # library values, not evidence: vendor figures are a small minority and nothing is measured.
    assert sources["datasheet"] < len(rows) / 5, "say plainly how little of this comes from vendors"


def test_an_unordered_range_is_caught():
    broken = json.loads(json.dumps(DATA, ensure_ascii=False))
    broken["sim"]["parameters"]["septum.thickness_mm"]["range"] = [0.4, 0.2]
    assert any("not ordered" in p for p in check.problems(broken))


def test_every_item_says_whether_it_can_be_simulated_today():
    for key, item in ITEMS.items():
        assert item["simulation"] in check.SIMULATION, key
    ready = [k for k, v in ITEMS.items() if v["simulation"] == "ready"]
    assert ready, "at least one part must be usable in simulation now"


def test_the_csv_view_matches_the_catalog():
    rows = list(csv.DictReader(check.VIEW.open()))
    assert [r["编号"] for r in rows] == list(ITEMS)
    assert list(rows[0]) == check.COLUMNS
    for row in rows:
        item = ITEMS[row["编号"]]
        assert row["类别"] == item["class"] and row["仿真"] == item["simulation"]
        assert row["改自"] == (item.get("modification") or {}).get("base", "")


def test_the_old_catalogs_are_not_touched():
    """New lines get new files. The v1 catalogs and their reviews stay as they are."""
    assert len(DATA["old_parts"]) == 18 and len(DATA["old_instruments"]) == 18
    assert "carrier-a" not in DATA["old_parts"]
    queue = list(csv.DictReader((ROOT / "library/standards/review.csv").open()))
    assert len(queue) == 19


def test_nothing_in_the_library_needs_a_wider_gripper_than_the_main_line_has():
    """The main line opens to 72 mm, so a 96-well plate's 85.48 mm short side is out of reach.
    Plates ride on the carrier instead, and the carrier's grip face must fit."""
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    values = json.loads((root / "library/parts/lab-v1-sim.json").read_text())["parameters"]
    grip = values["carrier.grip_width_mm"]["value"]
    assert grip <= 72 - 12  # 12 mm of clearance, per the gripper's per-finger tolerance


def test_every_hardware_item_says_which_version_it_belongs_to():
    """Two hardware versions share one library, so an item without a version mark is ambiguous."""
    from scripts import library_check

    data = library_check.load()
    hw = library_check.hardware(data)
    assert hw, "the hardware catalogs are empty"
    assert {i["version"] for i in hw.values()} <= {"gantry", "arm", "shared"}
    assert library_check.problems(data) == []


def test_the_two_lists_reusing_R01_and_R02_did_not_collide():
    """PCR v6 and the arm list both number items R01 and R02 for different things."""
    from scripts import library_check

    ids = set(library_check.items(library_check.load()))
    assert not {"R01", "R02"} & ids
    assert {"a-ur12e", "a-base"} <= ids


def test_dimensions_that_scale_with_tube_size_are_not_recorded_as_one_number():
    """13.9s, 6.32s, 4.15s, 0.70s and 14.4s x 12.4s x 1.7s scale with the tube: EP 1, thin 0.6.
    Recording only the EP figure would have the thin-wall set read wrong."""
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    items = json.loads((root / "library/parts/hw-v1.json").read_text())["items"]
    affected = ["g-rail-face", "g-sleeve-ledge", "g-sleeve-clip", "g-tube-shoulder"]
    for key in affected:
        item = items[key]
        assert item["scale"]["s"] == {"ep15": 1.0, "pcr200": 0.6}
        for field in item["scale"]["scaled_fields"]:
            assert set(item["spec"][field]) == {"s1_ep", "s06_thin"}
        for field in item["scale"]["not_scaled"]:
            assert not isinstance(item["spec"].get(field), dict)
    clip = items["g-sleeve-clip"]["spec"]
    assert clip["gap_to_shoulder"] == 0.056  # the gap carries no s in the source
    assert clip["segment_length"]["s06_thin"] == 2.49


def test_every_item_says_which_lab_route_it_serves():
    """Both routes stay: A adapts to a human lab and keeps cap opening, B is fully automated."""
    from collections import Counter
    from scripts import library_check

    data = library_check.load()
    counts = Counter(i["route"] for i in library_check.items(data).values())
    assert set(counts) <= {"A", "B", "shared"}
    assert counts["A"] and counts["B"], "a route with no parts cannot be costed"
    assert library_check.problems(data) == []


def test_cap_opening_parts_are_kept_not_dropped():
    """Cap opening is frozen as a stored capability of route A, so its parts stay in the library."""
    from scripts import library_check

    items = library_check.items(library_check.load())
    for key in ("r-blade", "r-rack-leaf", "r-device-door", "r-device-drawer"):
        assert items[key]["route"] == "A"


def test_the_aiming_budget_adds_up(spec_values=None):
    """The seat's accept criterion only holds while the whole aiming chain fits in the tolerance."""
    rows = DATA["sim"]["parameters"]
    chain = ["aim.gantry_mm", "seat.accept_offset_mm", "aim.tube_in_bore_mm",
             "seat.pin_clearance_mm", "aim.septum_centring_mm"]
    total = sum(rows[name]["value"] for name in chain)
    assert total <= rows["needle.aim_tolerance_mm"]["value"], total
    # The gantry is the largest single term, so it is the one to watch at selection time.
    assert rows["aim.gantry_mm"]["value"] == max(rows[name]["value"] for name in chain)
