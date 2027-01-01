"""Additional cross-field checks and planning heuristics for C2 dry observations.

The caller applies the frozen checks first. IDs are opaque, case-sensitive
strings. The inventory's vacancy markers cannot stand for an object or order.
"""

from policies.capabilities_v1.core import ok, require


def identifier(value):
    return (
        isinstance(value, str)
        and bool(value)
        and value.strip() == value
        and value not in {"free", "empty"}
    )


def unique(items):
    return all(map(identifier, items)) and len(items) == len(set(items))


def number(value):
    # In particular, JSON true is not a positive quantity.
    return type(value) in (int, float)


def bit(value):
    return type(value) is bool or (type(value) is int and value in (0, 1))


def _plan(code, o):
    if code == "PLAN01":
        require(
            identifier(o["order"])
            and all(type(o[k]) is int and o[k] > 0 for k in ("revision", "approved"))
            and isinstance(o["allowed"], list)
            and unique(o["allowed"]),
            "approval",
        )
        for item, task, _, amount in o["targets"]:
            require(
                identifier(item)
                and number(amount)
                and (task != "move" or int(amount) == amount),
                "quantity",
            )
    elif code == "PLAN02":
        require(
            identifier(o["order"])
            and isinstance(o["slots"], list)
            and unique(o["slots"])
            and unique(o["route"] + [o["device"], o["home"]]),
            "reservation",
        )
    elif code == "PLAN03":
        require(
            identifier(o["model"])
            and all(bit(o[k]) for k in ("homed", "brake", "guard"))
            and all(number(end) and end > 0 for end in o["limits"])
            and all(map(number, o["encoder"])),
            "interlock",
        )
    elif code == "PLAN04":
        ready_by_name = {}
        for name, skill, unit, lo, hi, ready in o["tools"]:
            require(
                all(map(identifier, (name, skill, unit)))
                and bit(ready)
                and number(lo)
                and number(hi)
                and lo <= hi
                and ready_by_name.setdefault(name, ready) == ready,
                "tool-catalog",
            )
        for task, unit, value in o["goals"]:
            require(
                number(value) and (unit != "item" or value > 0 and int(value) == value),
                "quantity",
            )
    elif code == "PLAN05":
        require(number(o["deadline"]), "deadline")
        for name, resources, duration, parents in o["jobs"]:
            require(
                identifier(name)
                and number(duration)
                and isinstance(resources, list)
                and unique(resources)
                and isinstance(parents, list)
                and unique(parents),
                "dependency",
            )


def _stock(code, o):
    if code == "STORE01":
        require(
            bit(o["intact"])
            and unique([o["serial"], o["carrier"], o["lot"]])
            and identifier(o["origin"])
            and isinstance(o["known"], list)
            and unique(o["known"]),
            "inventory",
        )
    elif code == "STORE02":
        rows = o["candidates"]
        require(
            unique([row[0] for row in rows]) and unique([row[1] for row in rows]),
            "duplicate-stock",
        )
        require(
            number(o["height"])
            and o["height"] > 0
            and all(number(r[4]) and r[4] >= 0 and bit(r[6]) for r in rows),
            "storage",
        )
    elif code == "STORE03":
        occupied = [v for v in o["before"].values() if v != "empty"]
        require(bit(o["obstruction"]) and unique(occupied), "inventory")
    elif code == "STORE04":
        # Once the receiver has taken load it must retain it, and the donor
        # cannot reacquire it. Repeated readings of any phase are allowed.
        direction = 1 if o["dst"] > o["src"] else -1
        levels = o["levels"]
        require(
            all(type(i) is int for i in levels)
            and all(direction * (b - a) >= 0 for a, b in zip(levels, levels[1:])),
            "level-reversal",
        )
        donor, receiver = 1, 0
        for a, b in o["support"]:
            require(
                bit(a) and bit(b) and a <= donor and b >= receiver,
                "handoff-reversal",
            )
            donor, receiver = a, b
    elif code == "STORE05":
        require(
            o["seen"]
            and all(map(identifier, o["seen"]))
            and all(
                identifier(slot) and number(left) and identifier(state)
                for slot, left, state in o["seen"].values()
            ),
            "inventory",
        )


def _consumables(code, o):
    if code == "TIP01":
        require(
            type(o["size"]) is int
            and "new" in o["holes"]
            and identifier(o["request"])
            and identifier(o["lot"]),
            "empty-box",
        )
    elif code == "TIP02":
        # Keys are canonical zero-based indices. Do not allocate a second hole
        # when an earlier reservation is still associated with this action.
        claims = o["claims"]
        require(
            identifier(o["order"])
            and set(o["holes"]) <= {"new", "spent"}
            and set(claims) <= {str(i) for i in range(len(o["holes"]))}
            and all(map(identifier, claims.values()))
            and o["order"] not in claims.values(),
            "conflicting-claim",
        )
    elif code == "TIP03":
        require(
            type(o["hole"]) is int
            and identifier(o["order"])
            and identifier(o["lot"])
            and identifier(o["scan"])
            and set(o["prior"]) <= {"new", "spent"}
            and isinstance(o["compatible"], list)
            and unique(o["compatible"])
            and all(map(bit, o["present"])),
            "attachment",
        )
    elif code == "TIP04":
        require(
            all(
                type(i) is int and i >= 0
                for i in [o["hole"], *o["spent"], o["bin_before"], o["bin_after"]]
            )
            and identifier(o["action"])
            and identifier(o["receipt"])
            and len(set(o["spent"])) == len(o["spent"])
            and all(map(bit, o["present"])),
            "collection-count",
        )
    elif code == "TIP05":
        require(
            all(map(bit, o["seals"].values()))
            and all(map(identifier, o["receiving"].values())),
            "unsealed",
        )
    elif code == "TIP06":
        bins = o["bins"]
        require(
            type(bins["solid_count"]) is int
            and bins["solid_count"] >= 0
            and number(bins["liquid_ul"])
            and bins["liquid_ul"] >= 0
            and all(number(qty) for _, _, qty in o["events"]),
            "capacity",
        )
    elif code == "TIP07":
        require(
            isinstance(o["scope"], list)
            and unique(o["scope"])
            and isinstance(o["history"], list)
            and all(map(identifier, o["history"])),
            "scope",
        )
        # Never use a negative blank to understate a numerical upper bound.
        require(
            all(number(o[k]) for k in ("residue", "blank", "lod", "limit"))
            and _upper(o) <= o["limit"],
            "residue",
        )


def _upper(o):
    return o["residue"] + o["lod"] + max(0, -o["blank"])


def guard(code, obs):
    {"PLAN": _plan, "STORE": _stock, "TIP": _consumables}[code[:-2]](code, obs)


def _fewest_switches(obs, result):
    # Among the original minimum-span choices, cover the longest possible
    # prefix with one tool, then repeat. No sequence can switch later.
    active = set()
    route = []
    for index, (skill, unit, value) in enumerate(obs["goals"]):
        fits = [
            (hi - lo, name)
            for name, action, u, lo, hi, ready in obs["tools"]
            if ready and skill == action and unit == u and lo <= value <= hi
        ]
        width = min(fits)[0]
        choices = {name for span, name in fits if span == width}
        if active and active.isdisjoint(choices):
            route.extend([min(active)] * (index - len(route)))
            active = set()
        active = choices if not active else active & choices
    route.extend([min(active)] * (len(obs["goals"]) - len(route)))

    def switches(names):
        return sum(a != b for a, b in zip(names, names[1:]))

    return (
        ok(len(route), tools=route)
        if switches(route) < switches(result["change"]["tools"])
        else result
    )


def _compact(obs, result):
    # The accepted schedule supplies a topological order. Long downstream
    # chains go first. Fit other jobs into the first common resource gap.
    slots = result["change"]["slots"]
    jobs = {name: (res, dt, pred) for name, res, dt, pred in obs["jobs"]}
    tail = dict.fromkeys(jobs, 0)
    for name in reversed(slots):
        _, duration, parents = jobs[name]
        tail[name] += duration
        for parent in parents:
            tail[parent] = max(tail[parent], tail[name])
    calendar = {}
    new = {}
    for name in sorted(slots, key=tail.get, reverse=True):
        resources, duration, parents = jobs[name]
        start = max((new[p][1] for p in parents), default=0)
        busy = sorted(pair for r in resources for pair in calendar.get(r, []))
        for left, right in busy:
            if start + duration <= left:
                break
            start = max(start, right)
        new[name] = [start, start + duration]
        for r in resources:
            calendar.setdefault(r, []).append(new[name])
    total = max(finish for _, finish in new.values())
    return ok(total, slots=new) if total < result["value"] else result


def improve(code, obs, params, result):
    if code == "PLAN04":
        return _fewest_switches(obs, result)
    if code == "PLAN05":
        return _compact(obs, result)
    if code == "TIP07" and obs["blank"] < 0:
        return ok(_upper(obs), **result["change"])
    return result
