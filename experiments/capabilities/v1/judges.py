"""End-of-job audits, never exported as policy operations."""

from statistics import mean, pstdev
from policies.capabilities_v1.core import ok, require


def VOL07(
    destination,
    actual,
    initial_ul,
    final_ul,
    target_ul,
    tolerance_ul,
    loss_ul,
    residual_ul,
    in_flight_ul,
    debited_ul,
    disposed,
    violation,
):
    require(destination == actual, "misroute")
    require(
        disposed
        and not violation
        and target_ul > 0
        and tolerance_ul >= 0
        and in_flight_ul == 0
        and min(initial_ul, final_ul, loss_ul, residual_ul) >= 0,
        "violation",
    )
    delta = final_ul - initial_ul
    require(abs(debited_ul - delta - loss_ul - residual_ul) < 1e-6, "unbalanced")
    require(abs(delta - target_ul) <= tolerance_ul, "volume-error")
    return ok(
        delta - target_ul,
        delivered_ul=delta,
        receiver=actual,
        loss_ul=loss_ul,
        residual_ul=residual_ul,
    )


def MIX06(regions, observations, start, end, blank, reference):
    require(
        len(observations) >= 3
        and len(regions) == len(observations)
        and set(regions) == set(observations),
        "missing-region",
    )
    levels = [v - blank for v in observations.values()]
    require(
        min(levels) > 0 and 0 < end <= start and abs(mean(levels) - reference) <= 0.1,
        "control",
    )
    cv = pstdev(levels) / mean(levels)
    require(cv <= 0.05 and (start - end) / start <= 0.01, "heterogeneity")
    return ok(cv, loss=start - end, regions=len(regions))


AUDIT = {"VOL07": VOL07, "MIX06": MIX06}
