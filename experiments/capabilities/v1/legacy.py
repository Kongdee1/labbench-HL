"""Smoke runs of untouched public fixtures, never pooled with the C1 study."""

import json
import platform
import subprocess
import sys
from pathlib import Path
import mujoco
import numpy
import PIL
from experiments.p0.v1.bench import NAMES, do_dock, development, rack
from experiments.p0.v1.policies import markers
from experiments.p1.v1 import device
from experiments.p1.v1.policies import adaptive
from experiments.p2.v1 import assembly
from experiments.p2.v1.policies import corridor

HERE = Path(__file__).resolve().parent
SEED = 40231


def external(name, code):
    src = (
        "import json; from run import *; "
        + code
        + "; print(json.dumps(rows, default=lambda x:x.item()))"
    )
    return json.loads(
        subprocess.check_output(
            [sys.executable, "-B", "-c", src], cwd=HERE.parents[1] / "multilevel" / name
        )
    )


def run():
    with development():
        out = dict(
            seed=SEED,
            base="c69b252",
            python=platform.python_version(),
            numpy=numpy.__version__,
            pillow=PIL.__version__,
            mujoco=mujoco.__version__,
            node=subprocess.check_output(["node", "-v"], text=True).strip(),
            assembly={
                mode: assembly.run(corridor, SEED, mode)
                for mode in ("nominal", "brake", "skew")
            },
            device={
                mode: device.run(adaptive, SEED, mode)
                for mode in ("normal", "drawer_block", "tight", "relock")
            },
            dock={
                g: do_dock(SEED, g, "settle")
                for g in ("reference", "combined", "stress")
            },
            rack={name: rack.cycle(name, SEED, markers.register) for name in NAMES},
        )
    out["island"] = external(
        "island_v2",
        "job=next(j for j in plans() if j['id']=='gl500' and j['f']==4); rows=[solve(job,0.15,0.001,obstacle=b)[0] for b in (False,True)]",
    )
    out["cars"] = external(
        "v3",
        "rows=[{k:v for k,v in dynamic(**args).items() if k in ('id','block','gust','drop','dt','peak','checks','passed','stop','events','duration')} for args in ({},{'block':2,'drop':8},{'id':'gl100','gust':True})]",
    )
    return (
        json.dumps(
            out,
            default=lambda x: x.item(),
            ensure_ascii=False,
            indent=1,
            allow_nan=False,
        )
        + "\n"
    )


if __name__ == "__main__":
    (HERE / "legacy.json").write_text(run())
