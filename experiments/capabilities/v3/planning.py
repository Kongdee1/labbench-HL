"""Additional empty-part orders. Score legal tool choices and resource calendars."""

from itertools import pairwise
from random import Random
from math import ceil


def p95(values):
    return sorted(values)[ceil(0.95 * len(values)) - 1]


def tool_orders(rng):
    count = rng.randint(3, 7)
    width = rng.randint(3, 8)
    tools = [
        [f"jaw{i}", "carry", "mm", i + 1, i + 1 + width, True] for i in range(count)
    ]
    tools.append(["spare", "carry", "mm", 1, 1 + width + count, True])
    tools.append(["busy", "carry", "mm", 1, 2, False])
    rng.shuffle(tools)
    goals = [
        ["carry", "mm", rng.randint(1, count + width)]
        for _ in range(rng.randint(4, 13))
    ]
    return dict(goals=goals, tools=tools)


def switch_score(obs, out):
    # Independent shortest-path oracle over the sets of compatible tools.
    route = out["change"]["tools"]
    cost = {}
    for goal, used in zip(obs["goals"], route, strict=True):
        sizes = {
            name: hi - lo
            for name, task, unit, lo, hi, available in obs["tools"]
            if available and [task, unit] == goal[:2] and lo <= goal[2] <= hi
        }
        best = min(sizes.values())
        choices = {k for k, v in sizes.items() if v == best}
        if used not in choices:
            raise ValueError("incompatible tool")
        cost = {
            k: min((v + (prev != k) for prev, v in cost.items()), default=0)
            for k in choices
        }
    return sum(a != b for a, b in pairwise(route)), min(cost.values())


def shared_orders(rng):
    resources = ["arm", "lane", "reader", "rack"]
    jobs = []
    for i in range(rng.randint(4, 11)):
        locks = rng.sample(resources, rng.choice([1, 1, 2]))
        parents = rng.sample([row[0] for row in jobs], rng.randint(0, min(i, 2)))
        jobs.append([f"step{i}", locks, rng.randint(1, 9), parents])
    rng.shuffle(jobs)
    return dict(jobs=jobs, deadline=sum(j[2] for j in jobs))


def duration(obs, out):
    slots = out["change"]["slots"]
    if set(slots) != {j[0] for j in obs["jobs"]}:
        raise ValueError("missing task")
    occupied = set()
    for name, resources, seconds, parents in obs["jobs"]:
        start, end = slots[name]
        if (
            start < 0
            or end - start != seconds
            or any(slots[p][1] > start for p in parents)
        ):
            raise ValueError("dependency or duration")
        ticks = {(unit, t) for unit in resources for t in range(start, end)}
        if occupied & ticks:
            raise ValueError("double booking")
        occupied.update(ticks)
    finish = max(b for _, b in slots.values())
    if finish != out["value"] or finish > obs["deadline"]:
        raise ValueError("deadline")
    return finish


def compare(seed, c2, c3):
    rng = Random(seed)
    for i in range(16):
        tools = tool_orders(rng)
        work = shared_orders(rng)
        for label, step in (("C2", c2), ("C3", c3)):
            route = step("PLAN04", tools)
            slots = step("PLAN05", work)
            changes, optimum = switch_score(tools, route)
            yield dict(
                seed=seed,
                index=i,
                version=label,
                switches=changes,
                optimum=optimum,
                seconds=duration(work, slots),
                route=route["change"]["tools"],
                slots=slots["change"]["slots"],
            )
