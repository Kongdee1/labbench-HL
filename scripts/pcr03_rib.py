"""Post-hoc dry clearance and nominal cantilever stress. Does not change or rerun the frozen study."""

import argparse
import csv
import json
import math
from hashlib import sha256
from pathlib import Path

import mujoco as mj
import numpy as np

from experiments.pcr.v3 import study, utility
from experiments.pcr.v3.model import HEAD, HERE, cell_model

ARCHIVE = HERE / "validation"
SECTIONS = {
    "centred": (3.0, 3.0, 0.0),
    "back": (3.0, 3.0, 1.25),
    "flat": (3.0, 1.0, 0.0),
}  # width, height, Z shift relative to round rib centre in mm
MARGIN = 0.20  # mm, expand the candidate envelope in all three axes
ENDS = (25, 26, 27, 29, 31)  # local X in mm, no change to the terminal contact surface


def stress(force, root, end, section):
    """End load normal to the rib at the nominal contact. N/mm² = MPa."""
    thin = 4 * force * (HEAD["nose_x"] - end) / (math.pi * HEAD["nose_radius"] ** 3)
    width, height, _ = SECTIONS[section]
    base = (
        6 * force * (HEAD["nose_x"] - root) / (width * height**2) if end > root else 0.0
    )
    return round(max(base, thin), 3)


def first_obstacle(m, tracks, root):
    """Nearest onset along head X of any intersecting outer box, with a fixed Y/Z section."""
    d = mj.MjData(m)
    head = m.body("head").id
    indices = np.flatnonzero(m.geom_bodyid != head)
    centres, radii = np.split(m.geom_aabb[indices] * 1000, 2, axis=1)
    nearest = {key: (math.inf, None) for key in SECTIONS}
    samples = 0
    for index, o in enumerate(tracks):
        for frame in o:
            samples += 1
            d.qpos[:] = frame[1 : 1 + m.nq]
            mj.mj_fwdPosition(m, d)
            rot = d.xmat[head].reshape(3, 3)
            pose = rot.T @ d.geom_xmat[indices].reshape(-1, 3, 3)
            centre = (d.geom_xpos[indices] - d.xpos[head]) @ rot * 1000
            centre += (pose @ centres[..., None]).squeeze(-1)
            centre[:, 2] -= HEAD["nose_z"]
            half = (np.abs(pose) @ radii[..., None]).squeeze(-1) + MARGIN
            for key, (width, height, z) in SECTIONS.items():
                mask = (
                    (centre[:, 0] + half[:, 0] >= root)
                    & (np.abs(centre[:, 1]) <= half[:, 1] + width / 2)
                    & (np.abs(centre[:, 2] - z) <= half[:, 2] + height / 2)
                )
                lo = np.where(mask, centre[:, 0] - half[:, 0], np.inf)
                j = int(np.argmin(lo))
                if lo[j] < nearest[key][0]:
                    nearest[key] = (
                        float(lo[j]),
                        dict(
                            part=m.geom(int(indices[j])).name,
                            tick=int(frame[0]),
                            operation=index,
                        ),
                    )
    return samples, nearest


def run():
    cases = []
    with np.load(ARCHIVE / "tracks.npz", allow_pickle=False) as bank:
        for r in study.read_probes(ARCHIVE):
            if r["fault"] != "normal":
                continue
            p = r["params"]
            m = cell_model(r["kind"], tuple(p["slot"]), tuple(p["xy"]))
            root = float((m.geom("stem").pos[0] + m.geom("stem").size[0]) * 1000)
            cases.append(
                (
                    f'{r["kind"]}.{r["zone"]}.{r["seed"]}',
                    m,
                    [bank[o["track"]] for o in r["operations"]],
                )
            )
        for t in json.loads((ARCHIVE / "utility.json").read_bytes()):
            name = t["task"]
            m = utility.tools(name, t["shift_mm"])[0]
            cases.append((f'{name}.{t["shift_mm"]}', m, [bank[t["track"]]]))
    details = []
    for name, m, tracks in cases:
        samples, nearest = first_obstacle(m, tracks, root)
        bounds = {
            key: dict(
                first_x_mm=round(x, 6) if witness else None,
                witness=witness,
                blocked=[end for end in ENDS if x <= end],
            )
            for key, (x, witness) in nearest.items()
        }
        details.append(dict(case=name, frames=samples, sections=bounds))
    with (ARCHIVE / "actions.csv").open() as f:
        peak = max(
            float(a["tool_N"])
            for a in csv.DictReader(f)
            if a["op"] == "close" and a["reason"] == "ok"
        )
    return dict(
        analysis="post-hoc outer boxes. Overlap requires review. No strength or certification claim.",
        source=sha256((ARCHIVE / "report.json").read_bytes()).hexdigest(),
        script=sha256(Path(__file__).read_bytes()).hexdigest(),
        step_ms=2,
        margin_mm=MARGIN,
        width_height_offset_mm=SECTIONS,
        root_mm=root,
        load_x_mm=HEAD["nose_x"],
        load_N=peak,
        frames=sum(d["frames"] for d in details),
        baseline_MPa=stress(peak, root, root, "centred"),
        summary=[
            dict(
                section=key,
                end_mm=end,
                stress_MPa=stress(peak, root, end, key),
                blocked=sum(end in d["sections"][key]["blocked"] for d in details),
            )
            for key in SECTIONS
            for end in ENDS
        ],
        details=details,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    dest = HERE / "rib-review.json"
    data = run()
    raw = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if parser.parse_args().check:
        if raw != dest.read_text():
            raise SystemExit("clearance review differs")
    else:
        dest.write_text(raw)
    print(data["summary"])
