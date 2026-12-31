"""Bundle the reviewed CSV and one paired example per condition for offline browsing."""

import csv
import gzip
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1] / "experiments/mobile_order/v1"


def bundle():
    with (HERE / "actions.csv").open(encoding="utf-8-sig") as data:
        actions = list(csv.DictReader(data))
    ids = {a["id"] for a in actions}
    assert len(ids) == len(actions)
    for row in actions:
        assert all(row.values()) and re.fullmatch(r"[A-Z]+\d\d", row["id"])
        path, _, fragment = row["source"].partition("#")
        target = HERE / path
        assert target.is_file() and (
            not fragment or f'id="{fragment}"' in target.read_text()
        ), target
    frozen = json.loads((RUN / "freeze.json").read_text())
    results = {}
    for name in frozen["selected"]:
        info = json.loads((RUN / f"validation/{name}.json").read_text())
        raw = gzip.decompress((RUN / f"validation/{name}.jsonl.gz").read_bytes())
        assert hashlib.sha256(raw).hexdigest() == info["sha256"]
        cases = {}
        for line in raw.splitlines():
            row = json.loads(line)
            assert all(command[0] in ids for command, _ in row["trace"])
            if row["seed"] == info["start"]:
                cases[row["group"]] = row
        assert set(cases) == set(info["groups"])
        results[name] = {"cases": cases, "metrics": info["metrics"]}
    return {"actions": actions, "versions": frozen["selected"], "results": results}


if __name__ == "__main__":
    text = json.dumps(bundle(), ensure_ascii=False, separators=(",", ":"))
    (HERE / "records.js").write_text("const records = " + text + ";\n", encoding="utf8")
