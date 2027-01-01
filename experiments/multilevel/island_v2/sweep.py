"""Independent clearance probe on saved poses. Run with Python + NumPy.

No solver import, command interpolation or policy changes. Units: mm, s, rad.
The axes used here are X across the workbench, Y up and Z towards the operator.
Positive SAT gaps bound the real distance from below. Negative gaps indicate
intersecting boxes at the decoded pose. Saved frames cannot exclude contacts
between samples; the full-step contact log remains authoritative.
"""

import base64
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LIB = HERE.parents[2] / "library"
OLD = LIB / "assemblies/island-b-v1.json"
NEW = LIB / "assemblies/island-b-v2.json"
PARTS = LIB / "parts/v1.json"
RIG = json.loads(NEW.read_text())
L = RIG["layout"]
ARM = RIG["arm"]
BASE = RIG["carrier"]
BOTTLES = json.loads(PARTS.read_text())
OBSTACLES = {o["name"]: o for o in L["obstacles"]}
OLD_TOWER = next(o for o in json.loads(OLD.read_text())["layout"]["obstacles"] if o["name"] == "B.tower")
OLD_OUTLET_Y = 203  # v1/audit.js, nozzle bottom


def decode(text):
    """Undo run.py's signed little-endian delta archive without re-simulation."""
    data = gzip.decompress(base64.b64decode(text, validate=True))
    q = np.frombuffer(data, dtype="<i4").reshape(-1, 31).cumsum(axis=0)
    if q[0, 0] != 0 or (np.diff(q[:, 0]) <= 0).any():
        raise ValueError("unexpected archive time order")
    # The first ten joints are 3 angles, then 7 slides rounded to 0.01 mm.
    scale = [1e4] + [1e6] * 3 + [100] * 7 + ([100] * 3 + [1e6] * 4) * 2
    return q[:, :25] / scale, q[:, 25:27] / 1000, q[:, 28]


def rotation(quat):
    w, x, y, z = (quat / np.linalg.norm(quat, axis=1, keepdims=True)).T
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    ).transpose(2, 0, 1)


class Separations:
    """Carrier against fixed planes or jaws in the wrist frame.

    Separating axes are the six box normals and nine edge cross products.
    Construct them once per pair of reference frames, then project each box.
    """

    def __init__(self, center, orientation):
        self.center = center
        self.orientation = orientation
        n = len(center)
        basis = np.broadcast_to(np.eye(3), (n, 3, 3))
        local = orientation.transpose(0, 2, 1)
        cross = np.cross(basis[:, :, None], local[:, None]).reshape(n, 9, 3)
        axes = np.concatenate((basis, local, cross), axis=1)
        lengths = np.linalg.norm(axes, axis=2)
        self.parallel = lengths < 1e-12
        self.axes = axes / np.where(self.parallel, 1, lengths)[:, :, None]
        self.fixed = np.abs(self.axes)
        self.moving = np.abs(self.axes @ orientation)

    def gap(self, part, center, size):
        # part is specified in carrier coordinates, center and size in the
        # second frame. The latter may translate, e.g. a sliding finger.
        delta = self.center + self.orientation @ part[:3] - center
        dist = np.abs(np.einsum("nki,ni->nk", self.axes, delta))
        dist -= self.moving @ (np.array(part[3:]) / 2)
        dist -= self.fixed @ (np.array(size) / 2)
        dist[self.parallel] = -np.inf
        # Gaps on three orthogonal axes apply simultaneously. Their vector
        # norm tightens the bound for a low plate below the tower cutout and
        # gives exact exterior distances in the axis-aligned nominal case.
        faces = np.maximum(dist[:, :6], 0).reshape(-1, 2, 3)
        bound = np.linalg.norm(faces, axis=2).max(axis=1)
        sat = dist.max(axis=1)
        return np.where(sat > 0, np.maximum(sat, bound), sat)


def components(radius):
    parts = {name: dims for name, *dims in BASE["boxes"]}
    s = BASE["sleeve"]
    for axis, ends in [(0, "LR"), (2, "NS")]:
        for side, end in zip((-1, 1), ends):
            center = [0, s["bottom"] + s["height"] / 2, 0]
            size = [s["span"], s["height"], s["span"]]
            size[axis] = s["thickness"]
            center[axis] = side * (radius + s["radialGap"] + size[axis] / 2)
            parts["insert" + end] = center + size
    return parts


def nominal():
    """Unperturbed full insertion including the tower's lower cutout."""
    center = np.array([[L["B"][0], L["deckY"], L["B"][1] - L["nestTravel"]]])
    projection = Separations(center, np.eye(3)[None])
    data = {}
    for key in RIG["bottleIds"]:
        bottle = BOTTLES[key]["spec"]
        parts = components(bottle["diameter"] / 2)
        rim = L["deckY"] + BASE["sleeve"]["bottom"] + bottle["height"]
        data[key] = {}
        for version, tower, nozzle_y in [
            ("v1", OLD_TOWER, OLD_OUTLET_Y),
            ("v2", OBSTACLES["B.tower"], L["nozzle"][1]),
        ]:
            gaps = {
                name: float(projection.gap(dim, tower["center"], tower["size"])[0])
                for name, dim in parts.items()
            }
            data[key][version] = dict(
                carrierTower=min(gaps.values()),
                nearest=min(gaps, key=gaps.get),
                bottleOutlet=nozzle_y - rim,
            )
    return data


def inspect(run, text):
    q, loads, support = decode(text)
    if abs(q[-1, 0] - run["duration"]) > run["dt"] + 0.0001 or q[0, 13] != L["slotZ"][run["f"] - 1]:
        raise ValueError("trace and order do not correspond")
    t, a, elbow, wrist, y, left, right, src = q[:, :8].T
    b = a + elbow
    yaw = b + wrist
    x = ARM["L1"] * np.cos(a) + ARM["L2"] * np.cos(b)
    z = ARM["L1"] * np.sin(a) + ARM["L2"] * np.sin(b)
    origin = np.column_stack([x, y, z])
    c, s = np.cos(yaw), np.sin(yaw)
    zeros = np.zeros_like(t)
    to_jaw = np.array([[c, zeros, s], [zeros, zeros + 1, zeros], [-s, zeros, c]]).transpose(2, 0, 1)
    cp = q[:, 11:14]
    rot = rotation(q[:, 14:18])
    world = Separations(cp, rot)
    local = Separations(np.einsum("nij,nj->ni", to_jaw, cp - origin), to_jaw @ rot)
    parts = components(BOTTLES[run["id"]]["spec"]["diameter"] / 2)
    minima = {}

    def record(name, pair, values, mask=None):
        if mask is not None:
            if not mask.any():
                return
            values = np.where(mask, values, np.inf)
        i = int(np.argmin(values))
        value = float(values[i])
        if name not in minima or value < minima[name]["mm"]:
            minima[name] = dict(mm=value, t=float(t[i]), frame=i, pair=pair)

    for label, tower in [
        ("carrierTower", OBSTACLES["B.tower"]),
        ("oldTower", OLD_TOWER),
        ("carrierC", OBSTACLES["C.west"]),
        ("carrierC", OBSTACLES["C.east"]),
    ]:
        for name, part in parts.items():
            record(label, name + " / " + tower["name"], world.gap(part, tower["center"], tower["size"]))

    # Project the bottom plate onto the horizontal footprint of the actual
    # load-bearing seat (support index I,A,B,C,O from run.py). The drawer
    # is one physical plate, not five independent support surfaces.
    plate = parts["plate"]
    center = cp + rot @ plate[:3]
    extent = np.abs(rot) @ (np.array(plate[3:]) / 2)
    for number, seat in enumerate("IABCO", 1):
        if seat in "IO":
            cx = (
                q[:, 7] - L["windowX"] - L["drawerTravel"]
                if seat == "I"
                else L["windowX"] + L["drawerTravel"] - q[:, 8]
            )
            cz = 0
            width, depth = 138, 644
        else:
            cx, cz = L[seat]
            if seat != "A":
                cz = cz - q[:, 9 if seat == "B" else 10]
            width, _, depth = L["nestSize"]
        for axis, loc, span in [(0, cx, width), (2, cz, depth)]:
            margin = span / 2 - extent[:, axis] - np.abs(center[:, axis] - loc)
            record(
                "seatEdge", "plate / " + seat + " " + ("X" if axis == 0 else "Z"), margin, support == number
            )

    # Rigid capped gl250 inventory shell from model.py: radius 35, height 148.
    # Each bottle moves with the actual I slide, not its set point.
    near_x = -L["windowX"] - L["drawerTravel"] + src - x
    loaded = (loads.min(axis=1) > 0) & (cp[:, 1] >= 213)
    for side, sign, half in [("L", -1, left), ("R", 1, right)]:
        for kind, fx, fy, fz, width, height, depth in BASE["fingers"]:
            name = kind + side
            box = np.column_stack([sign * (half + fx), zeros + fy, zeros + fz])
            size = [width, height, depth]
            low = y + fy - height / 2
            high = low + height
            if kind == "toe":
                record("toeTopPlane", name + " / seat plane", low - L["deckY"])
                for label, other in [
                    ("toeWeb", "web" + side),
                    ("toePlate", "plate"),
                    ("toeStop", "stop" + side + "N"),
                    ("toeStop", "stop" + side + "S"),
                ]:
                    record(label, name + " / " + other, local.gap(parts[other], box, size))
                # Depth of the toe's inner top edge behind the lip, measured
                # along carrier X at the less-embedded of the two Z endpoints.
                lip = parts["lip" + side]
                inner = box + [-sign * width / 2, height / 2, 0]
                axis = local.orientation[:, :, 0]
                edge = sign * np.sum((inner - local.center) * axis, axis=1) + depth / 2 * np.abs(axis[:, 2])
                record("loadedDepth", name + " / lip" + side, sign * lip[0] + lip[3] / 2 - edge, loaded)
            else:
                edge = "lip" + side
                record("stemLip", name + " / " + edge, local.gap(parts[edge], box, size))
                for end in "NS":
                    stop = "stop" + side + end
                    record("stemStop", name + " / " + stop, local.gap(parts[stop], box, size))
            for i, shelf_z in enumerate(L["slotZ"], 1):
                if i == run["f"]:
                    continue
                dz = shelf_z - z
                dx_local = np.abs(c * near_x + s * dz - box[:, 0]) - width / 2
                dz_local = np.abs(c * dz - s * near_x - fz) - depth / 2
                horizontal = np.hypot(np.maximum(dx_local, 0), np.maximum(dz_local, 0)) - 35
                vertical = np.maximum(low - L["deckY"] - 148, L["deckY"] - high)
                d = np.hypot(np.maximum(horizontal, 0), np.maximum(vertical, 0))
                record("jawInventory", name + " / I0" + str(i), d)

    # In link 1 coordinates the upper box spans X [0,L1], |Z| <= 65.
    # Both moving cylinders overlap its Y range. Include hub and pivot too.
    u = ARM["L1"] + ARM["L2"] * np.cos(elbow)
    v = ARM["L2"] * np.sin(elbow)
    upper = np.hypot(np.maximum(np.maximum(-u, u - ARM["L1"]), 0), np.maximum(np.abs(v) - 65, 0))
    for kind, radius in [("guide", 43), ("quill", 21)]:
        for other, d in [
            ("upper", upper),
            ("hub", np.hypot(u, v) - 65),
            ("pivot", np.hypot(u - ARM["L1"], v) - 51),
        ]:
            record(kind + "Link", kind + " / " + other, d - radius)

    return dict(
        id=run["id"],
        f=run["f"],
        mu=run["mu"],
        dt=run["dt"],
        samples=len(q),
        maxStep=round(float(np.diff(t).max()), 6),
        minima={name: {**m, "mm": round(m["mm"], 4)} for name, m in minima.items()},
    )


def main():
    checks, traces = HERE / "checks.json", HERE / "traces.json"
    rows = json.loads(checks.read_text())["runs"]
    traces_by_run = json.loads(traces.read_text())
    if not rows or len(rows) != len(traces_by_run):
        raise ValueError("unmatched runs and pose archives")
    cases = [inspect(r, trace) for r, trace in zip(rows, traces_by_run)]
    metrics = sorted({name for case in cases for name in case["minima"]})
    worst = {}
    for name in metrics:
        index = min(range(len(cases)), key=lambda i: cases[i]["minima"].get(name, {}).get("mm", np.inf))
        worst[name] = dict(run=index, **cases[index]["minima"][name])
    output = dict(
        units="mm, s, rad",
        samples=sum(c["samples"] for c in cases),
        maxStep=max(c["maxStep"] for c in cases),
        numpy=np.__version__,
        sha256={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [
                Path(__file__),
                checks,
                traces,
                OLD,
                NEW,
                PARTS,
                HERE / "model.py",
                HERE.parent / "island_v1/audit.js",
            ]
        },
        limits=[
            "Recorded poses only. Coordinates rounded to 0.01 mm, angles and quaternion components to 1e-6.",
            "Box SAT uses 15 axes. Positive gap is a lower bound. Near zero needs full-step contact review.",
            "No inference about motion between samples, hardware deflection, tolerances or contact forces.",
            "Expected toe-lip support, guide contact, bottle-liner and current seat contacts are not failure gates.",
            "loadedDepth is X engagement at the worse inner edge endpoint while both hooks carry and base Y >= 213.",
            "Run and frame indices are zero-based. seatEdge measures plate containment on the recorded supporting seat.",
            "toeTopPlane is vertical clearance above the infinite deck Y=14 seat plane.",
            "oldTower is a geometric overlay of the old tower only. No old-layout dynamics were rerun.",
            "Nominal outlet gap is from the bottle rim. Nozzle datum for v1 is from island_v1/audit.js.",
        ],
        nominal=nominal(),
        worst=worst,
        cases=cases,
    )
    (HERE / "sweep.json").write_text(
        json.dumps(output, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    )
    print(json.dumps({k: v for k, v in output.items() if k not in ("cases", "sha256", "limits")}, indent=2))


if __name__ == "__main__":
    main()
