"""Development-only, low-centre dry surrogate for the unmodified three-car harness."""

from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
import platform
import subprocess
import sys
from unittest.mock import patch
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
CAR = HERE.parents[1] / "multilevel/v3"


def evaluate(spec):
    mass, mu, part, dt, mode = spec
    sys.path.insert(0, str(CAR))
    import run, rig

    original = rig.tostring
    profile = {}

    def render(root, **kwargs):
        # A virtual insert occupying the lower part of a *dry dummy*, not a full bottle.
        body = root.find(".//body[@name='bottle']")
        inert = body.find("inertial")
        radius = float(body.find("geom").get("size").split()[0])
        old = float(inert.get("mass"))
        y = float(inert.get("pos").split()[1])
        h = 0.036
        z = h / 2
        com = (old * y + mass * z) / (old + mass)
        inertia = list(map(float, inert.get("diaginertia").split()))
        insert_radius = radius * 0.92
        extra = (
            mass * (3 * insert_radius**2 + h * h) / 12
            + (y - com) ** 2 * old
            + (z - com) ** 2 * mass
        )
        if mass:
            inert.set("pos", f"0 {com} 0")
            inert.set("mass", str(old + mass))
            inert.set(
                "diaginertia",
                rig.vec(
                    [
                        inertia[0] + extra,
                        inertia[1] + mass * insert_radius**2 / 2,
                        inertia[2] + extra,
                    ]
                ),
            )
            for geom in root.iter("geom"):
                if geom.get("name", "").startswith(("bottle.body", "tray.foot")):
                    geom.set("friction", f"{mu} .002 .0001")
        profile.update(
            com_mm=1000 * com,
            kg=old + mass,
            r_mm=insert_radius * 1000,
            height_mm=h * 1000,
        )
        return original(root, **kwargs)

    with patch.object(rig, "tostring", render):
        row = run.dynamic(
            id=part,
            dt=dt,
            drop=8 if mode != "nominal" else 0,
            gust=mode == "gust",
            block=2 if mode == "block" else 0,
        )
    return dict(
        profile=profile,
        added_kg=mass,
        mu=mu,
        mode=mode,
        **{k: v for k, v in row.items() if k not in ("rows", "marks")},
    )


def main():
    import mujoco, numpy

    specs = [
        (m, u, p, dt, mode)
        for m, u in [(0, 0.58), (0.85, 1.15), (1.1, 1.15)]
        for p in ("gl100", "gl250", "gl500")
        for dt in (0.001, 0.0005)
        for mode in ("nominal", "gust", "block")
    ]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(evaluate, specs))
    result = dict(
        provisional=True,
        python=platform.python_version(),
        mujoco=mujoco.__version__,
        numpy=numpy.__version__,
        node=subprocess.check_output(["node", "-v"], text=True).strip(),
        base="cef1631",
        files={
            f.name: sha256(f.read_bytes()).hexdigest()
            for f in [Path(__file__), CAR / "run.py", CAR / "rig.py", CAR / "routes.js"]
        },
        runs=rows,
    )
    path = HERE / "carrier.json"
    if path.exists():
        assert json.loads(path.read_text()) == result
    else:
        path.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    for r in rows:
        print(
            r["added_kg"],
            r["id"],
            r["mode"],
            r["dt"],
            r["passed"],
            r["stop"],
            r["peak"],
            r["events"][0]["pair"] if r["events"] else "",
        )


if __name__ == "__main__":
    main()
