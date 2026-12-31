"""Synthetic units only. Scale samples never enter a VOL action."""

from statistics import mean
from math import hypot, dist
from .core import require, ok


def stable(series):
    require(len(series) >= 4 and max(series) - min(series) <= 0.12, "unstable")
    return mean(series)


def CAL01(tool, channel, tip, lot, condition, span, certified):
    combo = [tool, channel, tip, lot, condition]
    require(certified.count(combo) == 1 and 0 < span[0] < span[1], "combination")
    return ok(span[1] - span[0], bound=combo, span=span)


def CAL02(before, after, correction_mg, ref, isolated):
    require(ref and isolated and abs(correction_mg) <= 0.2, "reference")
    delta = stable(after) - stable(before) + correction_mg
    require(delta > 0, "sign")
    return ok(delta, unit="mg", correction=correction_mg)


def CAL03(net_mg, rho, u_mass, u_rho, temperature, source):
    require(
        net_mg > 0
        and rho > 0
        and min(u_mass, u_rho) > 0
        and source
        and 0 < temperature < 50,
        "density",
    )
    v = net_mg / rho
    return ok(
        v, unit="µL", uncertainty=hypot(u_mass / rho, v * u_rho / rho), reference=source
    )


def CAL04(points, checks, combo, version, now, expires, approved):
    require(
        approved and now < expires and len(points) >= 3 and checks and len(combo) == 5,
        "review",
    )
    xs, ys = zip(*points)
    require(
        all(b > a for a, b in zip(xs, xs[1:]))
        and all(b > a for a, b in zip(ys, ys[1:]))
        and min(ys) > 0,
        "curve",
    )
    gradient = sum((x - mean(xs)) * (y - mean(ys)) for x, y in points) / sum(
        (x - mean(xs)) ** 2 for x in xs
    )
    offset = mean(ys) - gradient * mean(xs)
    require(all(xs[0] < x < xs[-1] and x not in xs for x, y in checks), "validation")
    error = max(abs(x * gradient + offset - y) for x, y in points + checks)
    require(error <= 0.5, "residual")
    return ok(
        error,
        curve=dict(
            combo=combo,
            version=version,
            expires=expires,
            span=[ys[0], ys[-1]],
            slope=gradient,
            offset=offset,
        ),
    )


def VOL01(source, destination, well, amount, tolerance, unit):
    require(
        unit in ("µL", "mL")
        and amount > 0
        and tolerance >= 0
        and source != destination
        and well,
        "volume",
    )
    factor = 1000 if unit == "mL" else 1
    return ok(
        amount * factor,
        unit="µL",
        tolerance_ul=tolerance * factor,
        well=well,
        original=[amount, unit],
        route=[source, destination],
    )


def check_curve(c):
    require(
        set(c) == {"span", "slope", "offset", "combo", "version", "expires"}
        and len(c["combo"]) == 5
        and len(c["span"]) == 2
        and 0 < c["span"][0] < c["span"][1]
        and c["slope"] > 0,
        "curve",
    )


def VOL02(curves, combination, now, amounts):
    for c in curves:
        check_curve(c)
    fits = [
        c
        for c in curves
        if c["combo"] == combination
        and now < c["expires"]
        and c["slope"] > 0
        and amounts
        and all(0 < c["span"][0] <= v <= c["span"][1] for v in amounts)
    ]
    require(len(fits) == 1, "range")
    c = fits[0]
    ticks = [(v - c["offset"]) / c["slope"] for v in amounts]
    require(min(ticks) > 0, "stroke")
    return ok(max(ticks), curve=c, ticks=ticks)


def VOL03(level, area, dead_ul, capacity_ul, occupied_ul, amount_ul):
    require(
        len(level) >= 2
        and min(level) > 0
        and max(level) - min(level) <= 0.2
        and area > 0
        and min(dead_ul, occupied_ul) >= 0,
        "level",
    )
    left = min(level) * area - dead_ul - amount_ul
    require(left >= 0 and 0 < amount_ul <= capacity_ul - occupied_ul, "capacity")
    return ok(left, available=True)


def VOL04(ticks, position, response, mounted):
    require(
        mounted
        and len(position) == len(response) >= 3
        and ticks > 0
        and all(a < b for a, b in zip(position, position[1:])),
        "motion",
    )
    require(
        abs(position[-1] - ticks) <= 0.1 and all(0.2 <= v <= 0.9 for v in response),
        "pressure",
    )
    return ok(max(response), loaded=True, stroke=position[-1], signal=mean(response))


def VOL05(destination, observed, signal, drip, travel):
    require(
        observed == destination and travel > 0 and len(signal) >= 2 and not drip, "drip"
    )
    drop = max(signal) - min(signal)
    require(min(signal) >= 0.2 and drop <= 0.1, "decay")
    return ok(drop, at=observed)


def VOL06(ticks, curve, now, signal, receiver, scan, air_gap, params):
    check_curve(curve)
    # Invert the published curve, compensate using only a dimensionless response.
    require(
        receiver == scan
        and not air_gap
        and now < curve["expires"]
        and 0.2 <= signal <= 0.9,
        "receiver",
    )
    g = curve["slope"]
    correction = params["compensation"] * (signal - 0.2)
    command = ticks + correction
    estimate = command * g + curve["offset"]
    lo, hi = curve["span"]
    require(
        g > 0
        and ticks > 0
        and lo <= ticks * g + curve["offset"] <= hi
        and lo <= estimate <= hi,
        "stroke",
    )
    return ok(
        command,
        receiver=receiver,
        command=command,
        estimated_ul=estimate - correction * g,
        version=curve["version"],
    )


def reconcile(request, events, tolerance):
    totals = {}
    actions = set()
    for key, place, v in events:
        require(key not in actions and place not in totals and v > 0, "duplicate")
        totals[place] = v
        actions.add(key)
    require(
        request
        and totals.keys() == request.keys()
        and all(abs(v - request[k]) <= tolerance for k, v in totals.items()),
        "mismatch",
    )
    return totals


def VOL08(source, targets, events, tolerance):
    amounts = reconcile(targets, events, tolerance)
    require(source not in amounts, "source")
    return ok(sum(amounts.values()), allocations=amounts, source=source, entries=events)


def VOL09(receiver, sources, events, tolerance):
    amounts = reconcile(sources, events, tolerance)
    require(receiver not in amounts, "receiver")
    return ok(
        sum(amounts.values()), contributions=amounts, receiver=receiver, entries=events
    )


def VOL10(before, removed, after_out, added, after_in, route, receipts):
    require(
        min(before, removed, after_out, added, after_in) >= 0
        and route == receipts
        and len(set(route)) == 2,
        "route",
    )
    require(
        abs(before - removed - after_out) < 0.01
        and abs(after_out + added - after_in) < 0.01,
        "balance",
    )
    return ok(after_in, residual=after_out, out_ul=removed, in_ul=added)


def VOL11(port, source, receiver, offset, record, closed, collision):
    require(
        record[:3] == [port, source, receiver]
        and closed
        and not collision
        and abs(offset) <= 0.5
        and record[3] > 0,
        "supply",
    )
    return ok(record[3], served=receiver, valve="closed")


def MASS01(tare, standard, certified_mg, capacity):
    base = stable(tare)
    error = stable(standard) - base - certified_mg
    require(0 < certified_mg and abs(error) <= 0.2 and max(standard) < capacity, "tare")
    return ok(error, tare=base, unit="mg")


def MASS02(tare, series, time_s, contact):
    require(not contact and time_s > 0, "external-force")
    return ok(stable(series) - tare, unit="mg", time_s=time_s)


def MASS03(receiver, observed, net, independent, reference_bias, target, tolerance):
    require(
        receiver == observed
        and abs(reference_bias) <= 0.15
        and abs(net - independent) <= 0.2,
        "common-mode",
    )
    require(
        max(abs(value - target) for value in (net, independent)) <= tolerance, "mass"
    )
    return ok(independent - target, accepted=receiver)


def MASS04(before, after, load, minimum):
    require(
        0 <= after < before
        and load >= minimum > 0
        and abs(before - after - load) <= 0.2,
        "bridged",
    )
    return ok(load, stock=after)


def MASS05(load, goal, tolerance, pulses, limit, net):
    transferred = 0
    for i, dose in enumerate(pulses[:limit]):
        require(
            0 < dose <= load - transferred and transferred + dose <= goal + tolerance,
            "flow",
        )
        transferred += dose
        if abs(transferred - goal) <= tolerance:
            require(
                abs(net - transferred) <= 0.1 and abs(net - goal) <= tolerance,
                "unconfirmed",
            )
            return ok(net, remaining=load - transferred, count=i + 1)
    require(False, "exhausted")


def MIX01(phase, drive, clearance):
    require(
        len(drive) >= 3
        and min(clearance) > 0
        and all(b > a for a, b in zip(phase, phase[1:])),
        "stall",
    )
    lag = max(abs(a - b) for a, b in zip(phase, drive, strict=True))
    require(lag <= 5, "lag")
    return ok(lag, turns=(phase[-1] - phase[0]) / 360)


def MIX02(path, target, slip):
    require(len(path) >= 4 and not slip, "slip")
    err = max(dist(a, b) for a, b in zip(path, target, strict=True))
    require(err <= 0.5, "trajectory")
    return ok(err, traced=len(path))


def MIX03(angles, requested, latches):
    require(
        len(angles) == len(latches) >= 3
        and all(latches)
        and all(abs(a - b) <= 2 for a, b in zip(angles, requested, strict=True)),
        "pose",
    )
    return ok(max(angles) - min(angles), closed=True)


def MIX04(force, offset, dt):
    require(
        0 < dt
        and len(force) == len(offset) >= 3
        and min(force) >= 0.5
        and max(force) <= 4
        and max(map(abs, offset)) <= 0.4,
        "contact",
    )
    return ok(len(force) * dt, continuous=True)


def MIX05(tool, records, cycles):
    require(
        len(records) == cycles > 0 and len({r[0] for r in records}) == cycles, "trace"
    )
    require(
        all(
            t == tool and a > 0 and abs(a - b) <= 0.5 and not bubble
            for key, t, a, b, bubble in records
        ),
        "loss",
    )
    return ok(sum(r[2] - r[3] for r in records), cycles=cycles)


def MIX07(components, reference, uniform):
    total = sum(components.values())
    require(
        uniform
        and reference.keys() == components.keys()
        and min(components.values()) > 0
        and abs(sum(reference.values()) - 1) < 1e-6,
        "ratio",
    )
    fractions = {k: v / total for k, v in components.items()}
    err = max(abs(v - reference[k]) for k, v in fractions.items())
    require(err <= 0.02, "reference")
    return ok(err, fractions=fractions)
