"""Run a live headless MO2 trial and optionally save all wrist images."""

import argparse
from PIL import Image
from .study import c3, LOCK, MODES, Mission, dispatch, channel, assess
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode", choices=MODES, default="normal")
    p.add_argument("--seed", type=int, default=68100)
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    params = c3.load(LOCK)["development"]["params"]
    with dispatch() as command, channel(params) as step:
        plant = Mission(a.seed, a.mode, step, True)
        try:
            r = plant.execute(command)
            r["issues"] = assess(plant, r)
            if a.output:
                a.output.mkdir(parents=True, exist_ok=False)
                for i, rgb in enumerate(plant.images):
                    Image.fromarray(rgb).save(a.output / f"wrist-{i:02}.png")
                (a.output / "model.xml").write_text(plant.xml)
                (a.output / "trace.json").write_bytes(c3.document(r))
            print({k: v for k, v in r.items() if k not in ("images", "trace")})
            return int(bool(r["issues"]))
        finally:
            plant.close()


if __name__ == "__main__":
    raise SystemExit(main())
