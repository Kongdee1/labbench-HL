"""Run H1 sequential and up to four H2 jobs sharing one simulated reader."""

import argparse
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from .study import control, work, workers, SCENES, review


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--width", type=int, choices=(2, 3, 4), default=4)
    p.add_argument("--scene", choices=SCENES, default="clean")
    p.add_argument("--seed", type=int, default=64000)
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    if a.width != 4 and a.scene != "clean":
        p.error("challenges need four orders")
    orders = work(a.seed, True)[: a.width]
    with TemporaryDirectory() as tmp, workers() as (run, step):
        base = control(step, orders)
        folder = a.output or Path(tmp) / "cell"
        result = review(run(folder, orders, a.scene), base)
        s = json.dumps(result, indent=2, ensure_ascii=False)
        if a.output:
            (folder / "batch.json").write_text(s + "\n")
        print(s)
        return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
