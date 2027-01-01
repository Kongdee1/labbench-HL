"""Post-freeze dry mechanical screens. These never change the registered outcomes."""

import argparse
import csv
from math import pi
import json
import numpy as np
import mujoco as mj
from experiments.pcr.v4.model import LOCK, ELASTIC, cell_model, VARIANTS, HERE
from experiments.pcr.v3.model import Y, dims, HEAD
from experiments.pcr.v3.audit import survey
from experiments.pcr.v4 import study


def gap_screen():
    for row in survey():
        s = dims(row["kind"])[0]
        # The shoulder is wider along Y. Include the opposing shoulders and
        # the tab over the other shoulder in the v3 vertical projection.
        h = LOCK["shoulder_y"] * s
        extra = row["dy"] - max(h * 2, 9.7 * s + h)
        yield dict(
            **row,
            shoulder_gap_mm=round(extra, 6),
            v4_clear=min(extra, row["gap_mm"]) > 0,
        )


def feet(m, frames):
    """Bound distance from both D05 feet to every other body at recorded positions.

    Work in the translating sleeve frame. Project oriented local bounding
    boxes to world axes. Their distance is a lower bound at a sampled pose.
    """
    runner = m.geom("runner0")
    top = runner.pos[2] + runner.size[2]
    centers = []
    half = []
    for i in (0, 1):
        g = m.geom("socketEnd" + str(i))
        bottom = g.pos[2] - g.size[2]
        centers.append([*g.pos[:2], (bottom + top) / 2])
        half.append([*g.size[:2], (bottom - top) / 2])
    sid = m.body("sleeve").id
    ids = np.flatnonzero(m.geom_bodyid != sid)
    # Fixed world geometry near a foot's swept volume. The projection
    # along X covers the entire travel and any small guide overrun.
    fixed = m.geom_bodyid == 0
    near = np.abs(m.geom_pos[:, 1] - Y * 0.001) <= 0.010 + np.linalg.norm(
        m.geom_aabb[:, 3:], axis=1
    )
    ids = ids[~fixed[ids] | near[ids]]
    a = m.geom_aabb[ids]
    d = mj.MjData(m)
    lower = 1.0
    name = ""
    for f in frames:
        d.qpos[:15] = f[1:16]
        d.qpos[-2:] = f[25:27]
        mj.mj_fwdPosition(m, d)
        rot = d.geom_xmat[ids].reshape(-1, 3, 3)
        pos = d.geom_xpos[ids] - d.xpos[sid] + np.einsum("ijk,ik->ij", rot, a[:, :3])
        radius = np.einsum("ijk,ik->ij", np.abs(rot), a[:, 3:])
        sep = np.abs(pos[:, None, :] - centers) - radius[:, None, :] - half
        sq = np.sum(np.maximum(0, sep) ** 2, axis=-1)
        v = sq.min()
        if v < lower:
            lower = v
            name = m.geom(int(ids[sq.argmin() // 2])).name
    return float(1000 * lower**0.5), name


def sample(variant):
    folder = HERE / "validation" / variant
    with np.load(folder / "tracks.npz", allow_pickle=False) as tracks:
        for r in study.read_probes(folder):
            if not (
                r["group"] == "paired"
                and r["zone"] == "middle"
                and r["fault"] == "normal"
            ):
                continue
            p = r["params"]
            m = cell_model(r["kind"], tuple(p["slot"]), tuple(p["xy"]), variant)
            f = np.concatenate([tracks[o["track"]] for o in r["operations"]])
            gap, other = feet(m, f)
            yield dict(
                kind=r["kind"],
                seed=r["seed"],
                samples=len(f),
                min_bound_mm=round(gap, 6),
                nearest=other,
            )


def summary(variant):
    folder = HERE / "validation" / variant

    def read(fname):
        with (folder / (fname + ".csv")).open() as f:
            return list(csv.DictReader(f))

    def stats(rows, cols):
        return {key: max(float(r[key] or 0) for r in rows) for key in cols}

    orders = read("actions")
    result = {
        "orders": stats(
            orders,
            ["deflection_mm", "tool_N", "keeper_N", "reaction_N", "jaw_N", "travel_mm"],
        )
    }
    for label in ["paired", "fresh"]:
        s = [
            r
            for r in read("probes")
            if r["group"] == label
            and r["zone"] == "middle"
            and r["fault"] in ("load", "normal")
        ]
        result[label] = stats(
            s,
            [
                "open_peak_N",
                "close_peak_N",
                "keeper_N",
                "reaction_N",
                "travel_mm",
                "deflection_mm",
            ],
        )
        result[label]["cases"] = len(s)
    length = ELASTIC["contact"] - ELASTIC["back_end" if variant == "back" else "root"]
    # Nominal end-load index only. No fillet, multiaxial stress, yielding or life estimate.
    for group in result.values():
        f = max(group.get(k, 0) for k in ("open_peak_N", "close_peak_N", "tool_N"))
        group["nominal_bending_MPa"] = round(
            4 * f * length / (pi * HEAD["nose_radius"] ** 3), 2
        )
    result["foot_screen"] = list(sample(variant))
    return result


def report():
    return dict(
        scope="Post-freeze CAD foot clearance, v4 pitch and equivalent force screen only",
        slots=list(gap_screen()),
        **{v: summary(v) for v in VARIANTS},
    )


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--check", action="store_true")
    info = report()
    output = HERE / "mechanical-review.json"
    raw = json.dumps(info, indent=2) + "\n"
    if arg.parse_args().check:
        if output.read_text() != raw:
            raise ValueError("mechanical review drift")
    else:
        output.write_text(raw)
    for v in VARIANTS:
        print(v, info[v])
