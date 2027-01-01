"""Faster response-aware titration that also leaves room for weaker samples.

The v3 halt came from a sample whose endpoint lay about 0.25 mL past the blind
80% addition: the 0.24 mL probing step then jumped the whole rise. The blind share
and the first step are therefore parameters here. Time is saved by ending the
buffer step once it is flat and by settling loosely away from the endpoint.
"""
from statistics import mean

from .adaptive import ENDPOINTS, titrate
from .baseline import Stop
from .careful import MIX_S, response_time


def quick_step_test(cup):
    """Use a 40 s buffer step when it flattens in time, else the full 120 s."""
    trace = cup.step_test(seconds=40)
    tail = mean(p for _, p in trace[-5:]) - mean(p for _, p in trace[-10:-5])
    if abs(tail) <= 0.02:
        return response_time(trace)
    return response_time(cup.step_test())


def zoned_settle(window_s, coarse, fine=0.01, near=(6.5, 9.8), limit_windows=15):
    """Settle to `fine` inside the near-endpoint pH zone and to `coarse` outside."""
    def read(cup):
        seen = [cup.observe() for _ in range(4)]
        return {k: mean(s[k] for s in seen) for k in seen[0]}

    def settle(cup):
        last = read(cup)
        for _ in range(limit_windows):
            cup.wait(window_s)
            now = read(cup)
            limit = fine if near[0] <= now["ph"] <= near[1] else coarse
            if abs(now["ph"] - last["ph"]) <= limit:
                return now
            last = now
        raise Stop("unstable_ph")
    return settle


def quick(make_rule, *, start=0.7, coarse=0.03, windows=0.5, slowest_s=30.0):
    def method(cup, expected_ml, step_ml):
        tau = quick_step_test(cup)
        if tau > slowest_s:
            raise Stop("probe_too_slow")
        settle = zoned_settle(max(4.0, windows * (tau + MIX_S)), coarse)
        return titrate(cup, expected_ml, make_rule(), ENDPOINTS["steepest"],
                       settle=settle, start=start)
    return method
