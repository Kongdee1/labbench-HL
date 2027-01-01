"""One-factor diagnostics sharing the original v3 solver and gust."""

import xml.etree.ElementTree as ET

import json
import hashlib
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
from . import carrier


def run(spec):
    mass, mu, part, dt, mode = spec
    if mass:
        return carrier.evaluate(spec)
    # Change only the two contact materials, including on the unweighted case.
    original = ET.tostring

    def render(root, **opts):
        for geom in root.iter("geom"):
            if geom.get("name", "").startswith(("bottle.body", "tray.foot")):
                geom.set("friction", f"{mu} .002 .0001")
        return original(root, **opts)

    import sys

    sys.path.insert(0, str(carrier.CAR))
    import rig

    with patch.object(rig, "tostring", render):
        return carrier.evaluate(spec)


def main():
    specs = [
        (m, u, p, dt, "gust")
        for m, u in [(0.85, 0.58), (0, 1.15)]
        for p in ("gl100", "gl250", "gl500")
        for dt in (0.001, 0.0005)
    ]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(run, specs))
    out = carrier.HERE / "factors.json"
    data = {
        "source": hashlib.sha256(
            (carrier.HERE / "factors.py").read_bytes()
        ).hexdigest(),
        "runs": rows,
    }
    if out.exists():
        assert json.loads(out.read_text()) == data
    else:
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    for r in rows:
        print(r["added_kg"], r["id"], r["dt"], r["passed"], r["stop"], len(r["events"]))


if __name__ == "__main__":
    main()
