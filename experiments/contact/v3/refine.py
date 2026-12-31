"""Post-hoc time-step diagnostics, separate from the frozen two-step study."""

from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import argparse
from datetime import datetime, timezone
import json
from .run import pin, save, git, evaluate
from .model import HERE


def run(out, workers):
    meta = json.loads((HERE / "sensitivity/manifest.json").read_text())
    if pin() != meta["inputs"] or git("status", "--porcelain"):
        raise ValueError("Changed inputs or dirty worktree")
    jobs = [(n, s, 0.00025) for n, s, dt in meta["cases"] if dt == 0.0005]
    out.mkdir(parents=True, exist_ok=False)
    save(
        out / "manifest.json",
        meta
        | dict(
            stage="post hoc diagnostic, same draws, quarter-millisecond",
            cases=jobs,
            started=datetime.now(timezone.utc).isoformat(),
            commit=git("rev-parse", "HEAD"),
            jobs=workers,
            script=sha256(Path(__file__).read_bytes()).hexdigest(),
            dependencies_source="original paired run, same interpreter and packages",
        ),
    )
    with (
        ProcessPoolExecutor(max_workers=workers) as pool,
        (out / "rows.jsonl").open("x") as stream,
    ):
        for row in pool.map(evaluate, jobs):
            print(json.dumps(row, allow_nan=False), file=stream, flush=True)
    assert pin() == meta["inputs"]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--jobs", type=int, default=6)
    a = p.parse_args()
    run(a.out, a.jobs)
