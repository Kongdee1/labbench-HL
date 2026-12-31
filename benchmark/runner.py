"""Public development rollouts and offline replay of trusted local traces."""

import gzip
import hashlib
import json
import time
from dataclasses import asdict
from pathlib import Path

from PIL import Image

from labbench.api import Pose
from labbench.task import T01

from .isolation import FrozenPolicy, isolated
from .record import RecordedCell
from .t01 import MAX_STEPS, VERSION, Frame, Sample, T01Evaluator


def replay(path: Path):
    with gzip.open(path, "rt") as stream:
        data = json.load(stream)
    if data["version"] != VERSION:
        raise ValueError("Incompatible trace version")
    frames = []
    for row in data["frames"]:
        for name, obj in row["objects"].items():
            row["objects"][name] = Sample(**{**obj, "pose": Pose(**obj["pose"])})
        frames.append(Frame(**row))
    return T01Evaluator().evaluate(T01, tuple(frames), abort=data["abort"])


def rollout(policy: FrozenPolicy, seed: int, output: Path):
    """No held-out mode. The parent owns physics, recording and all checks."""
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    frames, actions, feedback, latency, video = [], [], [], [], []
    abort = None
    with RecordedCell() as cell:
        obs = cell.reset(seed=seed)
        frames.append(cell.frame())
        try:
            with isolated(policy) as act:
                for step in range(MAX_STEPS):
                    feedback.append(
                        (
                            obs.joints_m,
                            obs.forces_n,
                            hashlib.sha256(obs.rgb).hexdigest(),
                        )
                    )
                    if step % 10 == 0:
                        video.append(Image.fromarray(obs.rgb).resize((320, 240)))
                    tick = time.monotonic()
                    action = act(obs)
                    latency.append(time.monotonic() - tick)
                    try:
                        obs = cell.step(action)
                    except ValueError:
                        abort = "invalid_action"
                        actions.append(repr(action))
                        break
                    actions.append(asdict(action))
                    frames.append(cell.frame())
        except TimeoutError:
            abort = "policy_timeout"
        except ConnectionError:
            abort = "policy_error"
    score = T01Evaluator().evaluate(T01, tuple(frames), abort=abort)
    elapsed = time.monotonic() - started
    trace = output / "trace.json.gz"
    with gzip.open(trace, "wt", compresslevel=2) as stream:
        json.dump(
            dict(
                version=VERSION,
                seed=seed,
                policy_sha256=policy.sha256,
                frames=[asdict(f) for f in frames],
                actions=actions,
                joints_forces_rgb_sha256=feedback,
                latency_s=latency,
                abort=abort,
            ),
            stream,
            allow_nan=False,
        )
    if replay(trace) != score:
        raise RuntimeError("Offline replay disagrees with original score")
    if video:
        video[0].save(
            output / "overview.gif",
            save_all=True,
            append_images=video[1:],
            duration=200,
            loop=0,
            optimize=False,
        )
    return dict(
        seed=seed,
        score=asdict(score),
        elapsed_s=elapsed,
        mean_latency_ms=1000 * sum(latency) / len(latency) if latency else None,
        trace_sha256=hashlib.sha256(trace.read_bytes()).hexdigest(),
    )
