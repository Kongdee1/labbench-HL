"""Device receipts and restart handling. Pure state transitions, no external writes."""

from .core import ok, require, digest


def DEV01(key, request, registry, ack):
    require(ack == [key, *request] and len(request) == 3, "ack")
    require(key not in registry or registry[key] == request, "conflict")
    return ok(
        int(key not in registry), registry={**registry, key: request}, accepted=key
    )


def DEV02(key, item, version, events, deadline):
    matched = [
        row for row in events if row[:3] == [key, item, version] and row[3] == "done"
    ]
    require(
        len(matched) == 1 and matched[0][4] and 0 <= matched[0][5] <= deadline,
        "pending",
    )
    return ok(matched[0][5], result=matched[0][4], key=key)


def DEV03(item, done, frames, budget):
    require(done and budget > 0, "incomplete")
    for i, (observed, released, clear) in enumerate(frames[:budget]):
        require(observed == item, "wrong-item")
        if released and clear:
            return ok(i + 1, retrieve=item)
    require(False, "wait")


def DEV04(samples, setpoint, start, finish, max_step, band):
    times, readings = zip(*samples)
    require(
        len(times) >= 2
        and times[0] == start < finish == times[-1]
        and all(0 < b - a <= max_step for a, b in zip(times, times[1:])),
        "gap",
    )
    error = max(abs(t - setpoint) for t in readings)
    require(error <= band, "temperature")
    return ok(
        error, interval=[start, finish], readings=list(readings), setpoint=setpoint
    )


def DEV05(carrier, approved, balanced, locked, stopped, access):
    require(
        carrier in approved
        and balanced
        and locked == [1, 1, 0]
        and stopped == [1, 0, 1]
        and access == [0, 0, 1],
        "interlock",
    )
    return ok(len(access), released=carrier)


def DEV06(source, assigned, outputs):
    require(
        outputs == assigned
        and len(set(outputs.values())) == len(outputs) > 0
        and source not in outputs.values(),
        "lineage",
    )
    return ok(len(outputs), lineage={k: [source, v] for k, v in outputs.items()})


def DEV07(binding, sample, raw, values):
    require(
        binding == sample
        and len(binding) == 4
        and raw.strip()
        and set(values) == set(binding[-1]),
        "identity",
    )
    missing = [k for k, v in values.items() if v == "missing"]
    require(len(missing) < len(values), "empty")
    return ok(
        len(values) - len(missing), missing=missing, unit=binding[2], file=digest(raw)
    )


def DEV08(request, observed, time, now, value, span, drift):
    require(
        request == observed
        and len(request) == 4
        and 0 <= now - time <= 5
        and span[0] <= value <= span[1]
        and abs(drift) <= 0.1,
        "sensor",
    )
    return ok(value, identity=observed, time=time)


def LOG01(item, home, observed, order, locks, supported, withdrawn):
    require(
        observed == [item, home]
        and locks.get(home) == order
        and supported
        and withdrawn,
        "return",
    )
    return ok(len(locks) - 1, locks={**locks, home: "free"}, returned=item)


def LOG02(binding, completed, raw, version):
    require(binding == completed and len(binding) == 3 and raw.strip(), "attribution")
    sha = digest(raw)
    return ok(
        len(raw.encode()),
        outbox=dict(binding=binding, sha=sha, version=version, raw=raw),
    )


def LOG03(outbox, ack, posted):
    key = outbox["binding"][0]
    sha = digest(outbox["raw"])
    require(
        len(ack) == 3 and ack[:2] == [key, sha] and ack[2] and outbox["sha"] == sha,
        "pending",
    )
    require(key not in posted or posted[key] == ack[1:], "conflict")
    return ok(int(key not in posted), posted={**posted, key: ack[1:]})


def LOG04(order, required, receipts, pending, closed):
    require(
        not pending
        and required
        and len(required) == len(set(required))
        and set(required) == set(receipts)
        and len(set(receipts.values())) == len(required),
        "open",
    )
    require(order not in closed, "duplicate")
    return ok(len(receipts), closed=closed + [order])


def ERR01(affected, owners, history, reason):
    require(affected and set(affected) <= owners.keys() and history, "manual-hold")
    good = [row for row in history if row[1]]
    require(good, "manual-hold")
    return ok(
        len(affected), frozen=affected, owners=owners, last=good[-1][0], reason=reason
    )


def ERR02(checkpoint, observed, frozen, epoch, seen):
    require(
        frozen
        and seen > epoch
        and set(observed) == {"station", "item", "support", "occupancy", "lock"}
        and checkpoint == observed
        and observed["support"]
        and observed["lock"],
        "hold",
    )
    return ok(seen - epoch, reconciled=True)


def ERR03(key, item, events, known):
    matches = [r for r in events if r[:2] == [key, item]]
    require(
        len(matches) == 1 and (key not in known or known[key] == matches[0][2]),
        "unresolved",
    )
    return ok(int(key not in known), log={**known, key: matches[0][2]}, reissue=False)


def ERR04(spill, adjacency, inventory):
    pending = [spill]
    blocked = set()
    while pending:
        place = pending.pop()
        require(place in adjacency and place in inventory, "hold-all")
        if place not in blocked:
            blocked.add(place)
            pending.extend(adjacency[place])
    items = sorted({item for site in blocked for item in inventory[site]})
    return ok(len(blocked), blocked=sorted(blocked), quarantine=items)


def ERR05(samples, limit):
    require(limit > 0 and samples, "hold")
    for i, (part, force, advance, supported) in enumerate(samples):
        require(supported, "manual-hold")
        if abs(force) > limit or advance <= 0:
            return ok(i, first=part, halt=True)
    require(False, "unconfirmed")


def ERR06(states, approved, expires, now, reconciled):
    require(
        approved
        and now < expires
        and reconciled
        and set(states.values()) <= {"pending", "failed", "done"},
        "no-resume",
    )
    pending = [k for k, v in states.items() if v == "pending"]
    return ok(
        len(pending),
        queue=pending,
        failures=[k for k, v in states.items() if v == "failed"],
    )
