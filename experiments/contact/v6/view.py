"""Generate an offline side-section viewer for a subset of the published runs."""

from itertools import product
import json
from .run import HERE, MODES, AXES, CORNERS, CFG, opening
from .contact import H, R, TOP, BOTTOM


def build():
    rows = []
    for i, s in enumerate(
        product(
            AXES + CORNERS, CFG["equivalent_release_N"], CFG["rest_deg"], CFG["tau_s"]
        )
    ):
        offset, load, rest, tau = s
        if offset != (0.5, 0.5, 0.5) or tau != 0.25 or load not in (13, 28, 35):
            continue
        group = {}
        for mode in MODES:
            frames = []
            result = opening(*s, mode, CFG["seed"] + i, frames)
            # Preserve the peak load even when thinning the time series.
            peak = max(range(len(frames)), key=lambda j: frames[j][3])
            ids = sorted(set(range(0, len(frames), 3)) | {peak, len(frames) - 1})
            group[mode] = dict(row=result, trace=[frames[j] for j in ids])
        rows.append(dict(load=load, rest=rest, runs=group))
    data = dict(rows=rows, hinge=H, radius=R, outline=TOP + BOTTOM[::-1])
    template = (HERE / "viewer.html").read_text()
    (HERE / "index.html").write_text(
        template.replace("/*data*/", json.dumps(data, separators=(",", ":")))
    )


if __name__ == "__main__":
    build()
