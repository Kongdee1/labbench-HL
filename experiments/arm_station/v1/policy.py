"""Decision functions receive job settings and simulated observations only."""

from math import isfinite
from statistics import median
from experiments.p1.v1.policies.adaptive import settled
from experiments.arm_metering.v1.study import release


def screening(packet, expected):
    if (
        not packet
        or packet["id"] != expected
        or not packet["certified"]
        or packet["age_s"] > 0.25
    ):
        return "evidence"
    blank, positive, trace = packet["blank"], packet["standard"], packet["readings"]
    if (
        len(trace) != 3
        or not all(map(isfinite, [blank, positive, *trace]))
        or abs(blank) > 0.003
        or abs(positive - 0.04) > 0.004
    ):
        return "reference"
    if max(trace) - min(trace) > 0.006:
        return "unstable"
    if packet["used"] or packet["legacy_flag"] or median(trace) - blank >= 0.010:
        return "replace"
    return "clear"


def empty(item, packets, expected):
    return (
        len(packets) == 2
        and all(
            p["item"] == item
            and p["tare_clear"]
            and not p["overload"]
            and not p["contact"]
            and 0 <= p["age_s"] <= 0.25
            and (tare := settled(p["tare"])) is not None
            and abs(tare - expected) <= 1
            and (ref := settled(p["reference"])) is not None
            and abs(ref - tare - 10000) <= 2
            for p in packets
        )
        and {p["channel"] for p in packets} == {0, 1}
    )


def weigh(item, target, packets):
    return release(packets, item, target)


def transport_permit(latch, angle_deg, net_mg, rho):
    # Reserve space for a transient, reading uncertainty and an imperfect seal.
    return (
        latch is True
        and abs(angle_deg) <= 1
        and isfinite(net_mg)
        and 0 < net_mg / rho <= 50000
    )
