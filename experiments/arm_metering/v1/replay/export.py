"""Bake archived nominal event times and FK positions into the offline viewer."""

import json
import csv
import sys
from .. import study as s, motion as m


def record():
    if s.signatures() != json.loads(s.FREEZE.read_text())["files"]:
        raise ValueError("simulation files changed")
    rows = s.read(s.HERE / "validation")
    payload = s.plans([0])
    data = {}
    for r in rows:
        if r["seed"] or r["fault"] != "none":
            continue
        name = r["name"]
        case = next(
            c for c in payload["runs"] if c["name"] == name and c["fault"] == "none"
        )
        if case["events"] != r["events"]:
            raise ValueError("V5 events do not match")
        frames = []
        t = 0
        xyz = case["events"][0]["xyz"]

        def add(at, q):
            points = m.k.forward(q)[0][:7]
            frames.append([at, points.round(4).tolist()])

        add(0, m.solve(tuple(xyz)))
        for e in case["events"]:
            if e["xyz"] != xyz:
                refs, _, _ = m.path(tuple(xyz), tuple(e["xyz"]), round(e["t"] - t, 10))
                for i in range(4, len(refs) - 1, 4):
                    add(t + (e["t"] - t) * i / (len(refs) - 1), refs[i])
            t, xyz = e["t"], e["xyz"]
            add(t, m.solve(tuple(xyz)))
        blind = next(x for x in rows if x["name"] == name and x["fault"] == "blind")
        data[name] = dict(
            config=case["c"],
            frames=frames,
            mg=r["verification_mg"],
            end=t,
            net=r["cup_mg"],
            miss=blind["false_release"],
            residue=blind["foreign_mg"],
        )
    return data


def summary(stream):
    rows = s.read(s.HERE / "validation")
    keys = "name seed fault ok accepted false_release reason target_mg cup_mg reading_mg max_delta_mg waste_mg spill_mg foreign_mg min_command_uL trips doses seconds".split()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        keys
        + ["verify_1_mg", "verify_2_mg", "pose_mm", "tilt_deg", "joint_speed_fraction"]
    )
    for r in rows:
        writer.writerow(
            [r[k] for k in keys]
            + (r["verification_mg"] or ["", ""])
            + [r["motion"][k] for k in ("peak_mm", "peak_deg", "speed_fraction")]
        )


if __name__ == "__main__":
    if sys.argv[1:] == ["csv"]:
        summary(sys.stdout)
    else:
        print(json.dumps(record(), separators=(",", ":"), allow_nan=False))
