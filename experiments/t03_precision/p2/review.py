"""Audit the paired archive and generate the tables and trace data for T03-P2."""

import base64
from collections import Counter
import csv
import gzip
import hashlib
from io import BytesIO, StringIO
import json
from math import ceil
from statistics import mean
from PIL import Image

from study import HERE, ARMS, FAULT, TEST, case, execute, frozen, sha, Controller
from analyze import summary
from panel import read


def load(name, groups):
    path = HERE / "archive" / name
    info = json.loads(path.with_suffix(".json").read_text())
    raw = gzip.decompress(path.with_suffix(".csv.gz").read_bytes())
    assert info["manifest"] == sha(HERE / "manifest.json")
    assert info["sha256"] == hashlib.sha256(raw).hexdigest()
    rows = list(csv.DictReader(StringIO(raw.decode())))
    assert len(rows) == info["rows"] == sum(groups.values()) * len(ARMS)
    expected = (
        (g, str(i), a) for g, n in groups.items() for i in range(n) for a in ARMS
    )
    for r, key in zip(rows, expected, strict=True):
        assert (r["group"], r["index"], r["arm"]) == key
    return {a: rows[i :: len(ARMS)] for i, a in enumerate(ARMS)}


def summarize(rows, groups):
    stats = {}
    for g in [*groups, "total"]:
        data = {
            a: [r for r in rows[a] if g == "total" or r["group"] == g] for a in ARMS
        }
        info = stats[g] = {a: summary(d) for a, d in data.items()}
        v = data["vision"]
        info["paired"] = Counter(
            r["ok"] + s["ok"] for r, s in zip(data["a4"], v, strict=True)
        )
        info["changed"] = sum(
            r["actions"] != s["actions"] for r, s in zip(data["meter"], v, strict=True)
        )
        info["veto"] = Counter(r["veto"] for r in v if r["veto"])
        info["failures"] = Counter(
            (r["outcome"] + "/" + (r["flags"] or "within"))
            for r in v
            if not int(r["ok"])
        )
    return stats


def calibration(rows):
    result = {}
    for key, water in [("water", "1"), ("granules", "0")]:
        d = [r for r in rows if r["water"] == water]
        err = sorted(
            abs(int(r["optical"]) - int(r["target"]) - int(r["error"])) / 1000
            for r in d
        )
        result[key] = dict(
            n=len(err),
            mae=mean(err),
            p95=err[ceil(0.95 * len(err)) - 1],
            maximum=max(err),
        )
    return result


def png(size, rgb):
    buf = BytesIO()
    Image.frombytes("RGB", size, rgb).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def trace(root, reserve, row):
    group, idx = row["group"], int(row["index"])
    scene = case(root, group, idx)
    frames = []
    out = execute(scene, group, "vision", reserve, frames)
    assert all(("" if v is None else str(v)) == row[k] for k, v in out.items())
    policy = Controller(scene.target, scene.water, reserve)
    log = []
    for panel, side, act, truth, opt, gap, t in frames:
        assert policy.step(panel, side) == act
        log.append(
            dict(
                panel=png((76, 60), panel),
                side=png((96, 240), side),
                act=act,
                truth=truth,
                opt=opt,
                gap=gap,
                time=round(t, 2),
                meter=read(panel),
            )
        )
    return dict(
        group=group,
        index=idx,
        target=scene.target,
        ok=out["ok"],
        outcome=out["outcome"],
        false_accept=out["false_accept"],
        veto=out["veto"],
        frames=log,
    )


def main():
    cfg = frozen()
    manifest = json.loads((HERE / "manifest.json").read_text())
    assert manifest["freeze"] == sha(HERE / "freeze.json")
    assert manifest["test"] == TEST and manifest["faults"] == FAULT
    test, faults = load("test", TEST), load("faults", FAULT)
    stats = dict(
        test=summarize(test, TEST),
        faults=summarize(faults, FAULT),
        camera=calibration(test["vision"]),
    )
    (HERE / "metrics.json").write_text(json.dumps(stats, indent=2) + "\n")

    def first(rows, group, col=None):
        return next(
            r
            for r in rows["vision"]
            if r["group"] == group and (col is None or r[col] == "1")
        )

    pairs = list(zip(test["a4"], test["vision"], strict=True))
    selection = [
        first(faults, "all"),
        next(
            v
            for a, v in pairs
            if v["group"] == "bursts" and a["ok"] == "0" and v["ok"] == "1"
        ),
        next(v for a, v in pairs if v["group"] == "bursts" and v["ok"] == "0"),
        *(first(test, g) for g in ("water", "slow", "beads", "shift")),
        first(faults, "bias5", "false_accept"),
        *(first(faults, g) for g in ("bias20", "all_beads", "scale", "occluded")),
    ]
    examples = [trace(manifest["root"], cfg["reserve"], r) for r in selection]
    (HERE / "examples.json").write_text(
        json.dumps(examples, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    main()
