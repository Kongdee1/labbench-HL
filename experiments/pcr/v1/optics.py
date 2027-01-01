"""Fixed educational gel phantom and readout. Only intensity profiles enter read()."""

from hashlib import sha256
from pathlib import Path
import numpy as np

GUIDE = Path(__file__).with_name("guide34.csv")
MARKS = np.array([766, 500, 300])
COLUMNS = "LABHD"
TOLERANCE = 0.10


def phantom(seed, identities, missing=None):
    # Illustrative synthetic fragments supplied by the kit, no biological amplification model.
    labels = {"H": 700, "D": 400, "A": 700, "B": 400}
    rng = np.random.default_rng(seed)
    x, y = np.meshgrid(np.arange(300), np.arange(128))
    slope = rng.uniform(76, 91)
    origin = rng.uniform(18, 23)
    pixels = rng.normal(17, 3, x.shape) + y * 0.035
    for n, tag in enumerate(identities):
        center = 30 + n * 60
        for length in MARKS if tag == "L" else [labels[tag]]:
            if tag == missing:
                continue
            row = origin + slope * np.log(MARKS[0] / length) + rng.uniform(-0.6, 0.6)
            amp = rng.uniform(128, 214)
            pixels += amp * np.exp(
                -0.5 * ((x - center) / 18) ** 8 - 0.5 * ((y - row) / 2.35) ** 2
            )
    return np.clip(np.rint(pixels), 0, 255).astype(np.uint8)


def profiles(pixels):
    return np.array(
        [np.median(pixels[:, i - 15 : i + 15], axis=1) for i in range(30, 300, 60)]
    )


def peaks(p):
    q = np.convolve(np.pad(p, 1, mode="edge"), [0.25, 0.5, 0.25], mode="valid")
    floor = np.percentile(q, 18)
    candidates = [
        i
        for i in range(1, len(q) - 1)
        if q[i] > q[i - 1]
        and q[i] >= q[i + 1]
        and q[i] - floor >= max(24, (q.max() - floor) * 0.35)
    ]
    chosen = []
    for i in sorted(candidates, key=lambda i: -q[i]):
        if all(abs(i - k) > 7 for k in chosen):
            chosen.append(i)
    return sorted(chosen)


def read(signals):
    signal = np.array(signals, dtype=float)
    if (
        signal.ndim != 2
        or signal.shape[0] != 5
        or signal.shape[1] < 16
        or not np.isfinite(signal).all()
    ):
        raise ValueError("invalid_capture")
    bands = {name: peaks(p) for name, p in zip(COLUMNS, signal, strict=True)}
    ticks = bands["L"]
    if len(ticks) != 3:
        raise ValueError("ladder")
    sizes = {}
    for tag in "HDAB":
        if len(bands[tag]) != 1:
            raise ValueError("control" if tag in "HD" else "sample")
        y = bands[tag][0]
        if not ticks[0] < y < ticks[-1]:
            raise ValueError("outside_scale")
        sizes[tag] = round(float(np.exp(np.interp(y, ticks, np.log(MARKS)))), 1)
    controls = {"H": 700, "D": 400}
    if any(abs(sizes[t] / bp - 1) > TOLERANCE for t, bp in controls.items()):
        raise ValueError("control")
    calls = {}
    for tag in "AB":
        matched = [t for t in controls if abs(sizes[tag] / sizes[t] - 1) <= TOLERANCE]
        if len(matched) != 1:
            raise ValueError("ambiguous")
        calls[tag] = matched[0]
    return dict(peaks=bands, bp=sizes, calls=calls)


def reference():
    data = np.loadtxt(GUIDE, delimiter=",", skiprows=1)
    signal = data[:, 1:].T
    return dict(
        sha256=sha256(GUIDE.read_bytes()).hexdigest(),
        row0=int(data[0, 0]),
        profiles=signal.tolist(),
        **read(signal),
    )
