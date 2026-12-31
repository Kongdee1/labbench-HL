"""State transitions over synthetic reservations, inventory and consumables."""

from .core import require, ok, digest


def PLAN01(order, revision, approved, targets, allowed, finish):
    require(
        order and revision == approved and targets and finish in allowed, "approval"
    )
    for item, task, unit, amount in targets:
        require(
            item
            and task in allowed
            and {"volume": "µL", "mass": "mg", "move": "item"}.get(task) == unit
            and amount > 0,
            "goal",
        )
    return ok(len(targets), order=order, revision=revision, plan=targets, end=finish)


def PLAN02(order, route, device, home, locks, slots):
    needs = route + [device, home]
    require(home in slots and route and len(needs) == len(set(needs)), "reservation")
    require(all(locks.get(k) in ("free", order) for k in needs), "busy")
    return ok(
        len(needs),
        owner=order,
        locks={**locks, **dict.fromkeys(needs, order)},
        reservation=digest(json_key(order, needs)),
    )


def json_key(key, parts):
    import json

    return json.dumps([key, parts], separators=(",", ":"))


def PLAN03(model, scan, limits, encoder, homed, brake, guard):
    require(model == scan and homed and guard and brake, "interlock")
    require(
        len(encoder) == len(limits) >= 2
        and all(0 <= v <= end for v, end in zip(encoder, limits)),
        "travel",
    )
    delta = abs(encoder[0] - encoder[1])
    require(delta <= 0.5, "skew")
    return ok(delta, enabled=model)


def PLAN04(goals, tools):
    chosen = []
    for action, unit, n in goals:
        fits = [
            (hi - lo, name)
            for name, skill, u, lo, hi, ready in tools
            if ready and skill == action and unit == u and lo <= n <= hi
        ]
        require(fits, "no-tool")
        chosen.append(min(fits)[1])
    require(chosen, "empty")
    return ok(len(chosen), tools=chosen)


def PLAN05(jobs, deadline):
    # Stable topological order with a separate calendar per exclusive resource.
    pending = {name: (resources, dt, pred) for name, resources, dt, pred in jobs}
    require(jobs and len(pending) == len(jobs), "duplicate")
    end, free, slots = {}, {}, {}
    while pending:
        ready = [k for k, (_, _, deps) in pending.items() if set(deps) <= end.keys()]
        require(ready, "cycle")
        for key in ready:
            res, dt, pred = pending.pop(key)
            require(res and dt > 0, "duration")
            start = max([free.get(r, 0) for r in res] + [end[q] for q in pred])
            end[key] = start + dt
            require(end[key] <= deadline, "deadline")
            free.update(dict.fromkeys(res, end[key]))
            slots[key] = [start, end[key]]
    return ok(max(end.values()), slots=slots)


def STORE01(serial, carrier, lot, origin, label, known, intact):
    require(
        serial not in known
        and len({serial, carrier, lot}) == 3
        and intact
        and origin
        and label == serial,
        "quarantine",
    )
    return ok(
        len(known) + 1,
        registered=serial,
        carrier=carrier,
        lot=lot,
        source=origin,
        label=label,
    )


def STORE02(candidates, now, zone, height, orientation):
    choices = [
        (expiry, item, cell)
        for item, cell, expiry, area, gap, facing, free in candidates
        if expiry > now
        and free
        and area == zone
        and gap >= height
        and orientation == facing
    ]
    require(choices, "no-stock")
    expiry, item, cell = min(choices)
    return ok(expiry - now, selected=item, cell=cell)


def STORE03(slot, before, after, window, obstruction):
    require(
        slot in before
        and window == before[slot]
        and window != "empty"
        and not obstruction,
        "feed",
    )
    require(
        after == {**before, slot: "empty"} and window not in after.values(), "neighbour"
    )
    return ok(len(after) - 1, issued=window, inventory=after)


def STORE04(src, dst, levels, support, tilt, extra):
    require(
        src != dst
        and levels[0] == src
        and levels[-1] == dst
        and all(1 <= i <= 5 for i in levels),
        "level",
    )
    require(
        support[0] == [1, 0]
        and support[-1] == [0, 1]
        and [1, 1] in support
        and all(a or b for a, b in support)
        and not extra,
        "support",
    )
    peak = max(map(abs, tilt))
    require(len(tilt) == len(support) and peak <= 3, "tilt")
    return ok(peak, level=dst, owner="destination")


def STORE05(book, seen, receipts):
    require(set(book) == set(seen) == set(receipts), "missing-item")
    require(len({v[0] for v in seen.values()}) == len(seen), "duplicate-slot")
    for item, (slot, left, state) in seen.items():
        require(
            book[item] == [slot, left, state] and left >= 0 and receipts[item] == slot,
            "reconcile",
        )
    return ok(sum(v[1] for v in seen.values()), posted=sorted(seen))


def TIP01(request, scan, lot, observed_lot, orientation, holes, size):
    require(
        request == scan
        and lot == observed_lot
        and orientation == 0
        and len(holes) == size
        and set(holes) <= {"new", "spent"},
        "box",
    )
    return ok(holes.count("new"), box=scan, lot=lot, holes=holes)


def TIP02(box, holes, claims, order):
    available = [i for i, v in enumerate(holes) if v == "new" and str(i) not in claims]
    require(available, "reserved")
    idx = available[0]
    return ok(idx, box=box, hole=idx, claims={**claims, str(idx): order})


def TIP03(hole, owner, order, prior, after, tool, compatible, present, lot, scan):
    require(
        tool in compatible
        and owner == order
        and lot == scan
        and 0 <= hole < len(prior),
        "type",
    )
    require(
        prior[hole] == "new"
        and after == prior[:hole] + ["spent"] + prior[hole + 1 :]
        and present == [1, 1],
        "attachment",
    )
    return ok(len(present), mounted=tool, hole=hole, lot=lot)


def TIP04(hole, spent, present, bin_before, bin_after, receipt, action):
    require(
        hole in spent
        and present == [0, 0]
        and receipt == action
        and bin_after == bin_before + 1,
        "unconfirmed",
    )
    return ok(bin_after, empty=True, used=hole, recorded=action)


def TIP05(packages, receiving, seals, ack):
    require(
        packages
        and len(set(receiving.values())) == len(packages)
        and set(packages) == set(ack) == set(seals) == set(receiving),
        "destination",
    )
    for item, state in packages.items():
        require(
            seals[item]
            and state in ("empty-box", "full-bin")
            and ack[item] == receiving[item],
            "unsealed",
        )
    return ok(len(ack), retired=sorted(ack))


def TIP06(bins, events):
    remaining = dict(bins)
    require(set(bins) == {"liquid_ul", "solid_count"} and events, "ledger")
    for source, to, qty in events:
        require(source == to and source in bins and 0 < qty <= remaining[to], "waste")
        require(source != "solid_count" or int(qty) == qty, "count")
        remaining[to] -= qty
    return ok(remaining["liquid_ul"], remaining=remaining)


def TIP07(part, history, assay, limit, lod, residue, blank, scope):
    require(
        part == assay
        and history
        and set(history) <= set(scope)
        and 0 < lod <= limit
        and abs(blank) <= lod,
        "unresolved",
    )
    require(residue >= 0 and residue + lod <= limit, "residue")
    return ok(residue + lod, cleared=part)
