"""Unpaired checks of the proposed nominal assembly. Keep v2 pair counts separate."""

import concurrent.futures as cf
import json
from rig import HERE, V
from collect import process


def cases():
    for id in V["liner"]["heights"]:
        for i in (1, 2, 3):
            yield dict(id=id, block=i)
        for dt in (0.001, 0.0005):
            yield dict(id=id, gust=True, dt=dt)


if __name__ == "__main__":
    with cf.ProcessPoolExecutor(6) as pool:
        data = list(pool.map(process, cases()))
    (HERE / "extra.json").write_text(
        json.dumps(
            dict(runs=[r for r, _ in data], traces=[t for _, t in data]),
            ensure_ascii=False,
        )
        + "\n"
    )
    for r, _ in data:
        print(r["id"], r["block"], r["dt"], r["stop"], r["peak"])
