"""V4 acceptance plus independent checks of time, lag, section load and clearance."""

import numpy as np
from ..v4 import audit as previous
from ..v3.audit import series
from ..v3.model import Y, dims
from .model import SENSOR, Fit, LOCK
from .feedback import ticks
from .strength import margins


def check(r, tracks, pixels=None):
    ops = r["operations"]
    if len(ops) != len(tracks) or any(
        f.shape != (o["steps"] + 1, 38) or not np.isfinite(f).all()
        for f, o in zip(tracks, ops, strict=True)
    ):
        return ["samples"]
    interrupted = r.get("group") == "outage"
    if interrupted:
        # No such sensor fault exists in v4. Check its motion prefix and require a stop before pressure.
        errors = series(r, [f[:, :25] for f in tracks])
        if [o["reason"] for o in ops] != ["ok", "ok", "stale"] or tracks[-1][-1, 23]:
            errors.append("signal_stop")
        f = tracks[-1][-1]
        if f[34] - f[33] <= ticks(SENSOR["stale_ms"]):
            errors.append("premature")
    else:
        errors = previous.check(r, [f[:, :32] for f in tracks], pixels)
    fit = Fit(**r.get("fit", {}))
    for o, f in zip(ops, tracks, strict=True):
        delay = ticks(o["delay_ms"])
        time = f[:, 34]
        stamps = f[:, 33]
        valid = stamps >= 0
        if (
            not np.array_equal(time, 32 * np.arange(len(time)))
            or (np.diff(stamps) < 0).any()
            or (stamps[valid] % ticks(SENSOR["sample_ms"])).any()
            or (stamps[valid] + delay > time[valid]).any()
            or (f[:, 32] < 0).any()
        ):
            errors.append("sensor_clock")
        if (f[~valid, 32] != 0).any() or f[:, 32].max() > o["feedback_N"] + 1e-4:
            errors.append("sensor_value")
        peak = o["stress_MPa"]
        if (
            peak < 0
            or f[:, 36].max() > peak + 0.0002
            or any(o[k] != v for k, v in margins(peak).items())
        ):
            errors.append("stress")
        if o["tool_N"] > 0.001 and not peak:
            errors.append("no_wrench")
        if o["reason"] == "ok" and o["op"] in ("open", "close"):
            s = dims(o["kind"])[0]
            cover = (LOCK["shoulder_y"] - LOCK["lip_in"]) * s + fit.shoulder
            if (np.abs(f[:, 3] * 1000 - Y - fit.rail) >= cover).any():
                errors.append("side_cover")
        if o["reason"] == "ok" and o["op"] == "close":
            if (
                o["trigger_tick"] is None
                or o["snap_tick"] is None
                or o["trigger_tick"] < o["snap_tick"]
            ):
                errors.append("unload")
            elif not (
                delay
                <= o["trigger_tick"] - o["reading_tick"]
                <= ticks(SENSOR["stale_ms"])
            ):
                errors.append("lag")
        if not np.array_equal(
            f[:, 35],
            time >= o["trigger_tick"] + 1
            if o["trigger_tick"] is not None
            else np.zeros(len(time)),
        ):
            errors.append("release_trace")
    return errors
