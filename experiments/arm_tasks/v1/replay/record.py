"""Export only simulated nominal geometry, after matching the archived episodes."""

import base64
import gzip
import json
from experiments.arm_tasks.v1 import study


def record():
    freeze = json.loads((study.HERE / "freeze.json").read_text())
    dev = study.HERE / freeze["development"]
    if (
        study.signatures() != freeze["files"]
        or study.digest(dev / "rows.jsonl") != freeze["rows"]
    ):
        raise ValueError("inputs differ from frozen study")
    data = {}
    for row in study.read_rows(dev):
        if study.kind(row) != "nominal":
            continue
        task = row["task"]
        frames = []
        result = study.run(task, frames=frames)
        if result != {k: v for k, v in row.items() if k not in ("variation", "ok")}:
            raise ValueError(f"cannot reproduce {task}")
        model = study.rig.build(task, 0, row["dt"])
        data[task] = dict(
            frames=frames,
            geom=[
                (
                    model.geom(i).name,
                    int(model.geom_type[i]),
                    (model.geom_size[i] * 1000).tolist(),
                )
                for i in range(model.ngeom)
            ],
            events=row["events"],
            seconds=row["seconds"],
            sites=study.policy.stations(task),
        )
    if tuple(data) != study.TASKS:
        raise ValueError("missing scenes")
    payload = json.dumps(data, allow_nan=False, separators=(",", ":")).encode()
    return base64.b64encode(gzip.compress(payload, mtime=0)).decode()


if __name__ == "__main__":
    print(record())
