"""Post hoc 2x2 metrology comparison at the *same* final states, without new trials."""

import csv
import gzip
import json
from concurrent.futures import ProcessPoolExecutor
from audit_p3 import HERE, check, errors, scenario, window
from experiment import Head
from metrology import density, measure
from vision import estimate


def reread(args):
    root, old, new = args
    assert old["actions"] == new["actions"] and old["error"] == new["error"]
    g = old["group"]
    scene = scenario(root, g, int(old["index"]))
    head = Head(scene, g)
    # Audit-only reconstruction of the two synthetic observations at termination.
    truth = scene.target + int(old["error"])
    k = len(old["actions"].split()) - 1
    side = head.render(truth, k)
    band = window(side, scene.water)
    strip = head.capture(truth, k, band[0])
    ref = head.reference()
    nominal = 1000 if scene.water else 800
    calibrated = density(ref, scene.water)
    coarse = estimate(side, scene.water)
    fine = measure(strip, band, calibrated)
    assert coarse == int(old["optical"]) and fine == int(new["optical"])
    return ("water" if scene.water else "beads"), [
        (m - truth) / 1000
        for m in (
            coarse,
            round(coarse * calibrated / nominal),
            measure(strip, band, nominal),
            fine,
        )
    ]


def main():
    root = check()["root"]
    with gzip.open(HERE / "archive/test.csv.gz", "rt") as file:
        data = list(csv.DictReader(file))
    assert len(data) == 75000
    jobs = ((root, a, b) for a, b in zip(data[::3], data[2::3], strict=True))
    with ProcessPoolExecutor(3) as pool:
        values = list(pool.map(reread, jobs, chunksize=100))
    labels = ("coarse_fixed", "coarse_calibrated", "fine_fixed", "fine_calibrated")
    result = {
        name: {
            label: errors(err[i] for kind, err in values if kind == name)
            for i, label in enumerate(labels)
        }
        for name in ("water", "beads")
    }
    print(result)
    (HERE / "matched.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
