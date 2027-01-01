"""Synthetic geometry, image measurements and contact/encoder traces. Units mm, N, deg."""

from math import dist, hypot, sqrt
from statistics import mean, median
from .core import Halt, ok, require


def NAV01(start, goal, stowed, localization, clear, params):
    require(stowed and localization and clear, "brake")
    pos = start[:]
    path = [pos]
    for _ in range(18):
        error = dist(pos, goal)
        if error < 0.1:
            break
        gain = min(params["gain"], 50 / error)
        pos = [x + gain * (y - x) for x, y in zip(pos, goal, strict=True)]
        path.append(pos)
    return ok(dist(pos, goal), path=path, station=goal)


def NAV02(offset, heading, brake, latches, station):
    require(
        len(latches) >= 2
        and all(latches)
        and brake
        and abs(heading) <= 1
        and hypot(*offset) <= 2,
        "dock",
    )
    return ok(hypot(*offset), station=station, pose=[*offset, heading], locked=True)


def NAV03(joints, home, load, cover, latch, drip):
    delta = max(abs(a - b) for a, b in zip(joints, home, strict=True))
    require(delta <= 1 and load == "seated" and cover and latch and not drip, "inhibit")
    return ok(delta, travel=True)


def NAV04(lock, exit_mm, path_clear, owner, permit):
    require(
        not lock
        and path_clear
        and owner == permit
        and exit_mm[-1] >= 100
        and all(b >= a for a, b in zip(exit_mm, exit_mm[1:])),
        "keep-brake",
    )
    return ok(exit_mm[-1], release=owner)


def NAV05(path, obstacles, radius, margin, revision, current, reach):
    require(
        revision == current
        and len(path) > 1
        and obstacles
        and radius > 0
        and margin >= 0,
        "map",
    )
    # Minimum distance of every circular obstacle to every swept line segment.
    gaps = []
    for (x, y), (u, v) in zip(path, path[1:]):
        dx, dy = u - x, v - y
        length2 = dx * dx + dy * dy
        require(0 < sqrt(length2) <= reach, "segment")
        for a, b, r in obstacles:
            t = max(0, min(1, ((a - x) * dx + (b - y) * dy) / length2))
            gaps.append(hypot(x + t * dx - a, y + t * dy - b) - r - radius)
    require(min(gaps) >= margin, "clearance")
    return ok(min(gaps), permitted=path)


def ID01(station, scan, mark, transform, expected, age_ms):
    xy = [a + b for a, b in zip(mark, transform, strict=True)]
    error = dist(xy, expected)
    require(station == scan and 0 <= age_ms <= 100 and error <= 1, "relocalize")
    return ok(error, station=station, point=xy)


def ID02(item, carrier, slot, reads):
    rows = [r for r in reads if r[0] == item or r[1] == carrier or r[2] == slot]
    require(
        len(rows) == 1
        and rows[0][:3] == [item, carrier, slot]
        and rows[0][3] >= 0.95
        and rows[0][4],
        "rescan",
    )
    return ok(rows[0][3], bound=item, slot=slot, raw=rows[0][4])


def ID03(target, occupancy, point, others, radius):
    require(occupancy[target] == "free" and radius > 0, "occupied")
    gap = min(dist(point, [x, y]) - r - radius for x, y, r in others)
    require(gap >= 1, "neighbour")
    return ok(gap, reserved=target)


def locate(image, params):
    # Single-channel synthetic mark. Four-connected components, reject edge crops and ambiguity.
    h, w = len(image), len(image[0])
    require(all(len(row) == w for row in image), "frame")
    mask = {
        (x, y)
        for y, row in enumerate(image)
        for x, v in enumerate(row)
        if v >= params["threshold"]
    }
    candidates = []
    while mask:
        todo = [mask.pop()]
        region = []
        while todo:
            x, y = todo.pop()
            region.append((x, y))
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if q in mask:
                    mask.remove(q)
                    todo.append(q)
        if len(region) < 5:
            continue
        xs, ys = zip(*region)
        spans = (max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)
        if (
            sorted(spans) == [3, 7]
            and len(region) >= 19
            and min(xs) > 0
            and max(xs) < w - 1
            and min(ys) > 0
            and max(ys) < h - 1
        ):
            candidates.append([mean(xs), mean(ys), 90 if spans[1] > spans[0] else 0])
    require(len(candidates) == 1, "ambiguous")
    return candidates[0]


def ID04(image, params):
    x, y, angle = locate(image, params)
    return ok(x, axis=angle, center=[x, y])


def ID05(frames, budget, scale, params):
    require(scale > 0 and budget > 0, "camera")
    for i, frame in enumerate(frames[:budget]):
        try:
            x, y, axis = locate(frame, params)
        except Halt:
            continue
        return ok(i + 1, approach=[x * scale, y * scale], axis=axis)
    raise Halt("timeout")


def ID06(rack, mark, orientation, well, cells, item):
    require(rack == mark and orientation in (0, 180), "rack")
    a, b = well
    if orientation == 180:
        a, b = len(cells) - 1 - a, len(cells[0]) - 1 - b
    require(
        0 <= a < len(cells) and 0 <= b < len(cells[a]) and cells[a][b] == item, "well"
    )
    return ok(a * len(cells[0]) + b, index=[a, b], item=item)


def ID07(moved_at, frames, location, bounds, overlap):
    require(
        len(frames) == 2 and moved_at < frames[0][0] < frames[1][0] and not overlap,
        "stale",
    )
    errs = [dist(row[1:], location) for row in frames]
    require(
        max(errs) <= 1
        and all(
            0 <= v <= b for row in frames for v, b in zip(row[1:], bounds, strict=True)
        ),
        "moved",
    )
    return ok(max(errs), point=frames[-1][1:])


def PICK01(forces, neighbour, item):
    require(
        not neighbour
        and len(forces) >= 3
        and all(
            0.5 <= min(a, b) <= max(a, b) <= 5 and abs(a - b) <= 1 for a, b in forces
        ),
        "grip",
    )
    return ok(min(min(row) for row in forces), gripped=item)


def PICK02(jaw, object_z, others, clearance):
    require(len(jaw) >= 3 and object_z[-1] >= clearance > 0 and not others, "lift")
    slip = max(abs(x - y) for x, y in zip(jaw, object_z, strict=True))
    require(slip <= 0.6, "slip")
    return ok(slip, lifted=True)


def PICK03(path, goal, held, tilt, bounds):
    require(
        len(path) == len(held) == len(tilt) >= 2
        and all(held)
        and max(map(abs, tilt)) <= 3,
        "lost",
    )
    require(
        all(0 <= v <= b for point in path for v, b in zip(point, bounds, strict=True))
        and dist(path[-1], goal) <= 1,
        "bounds",
    )
    return ok(sum(map(dist, path, path[1:])), at=goal)


def PICK04(point, seat, tilt, load, wall):
    err = dist(point, seat)
    require(err <= 1 and abs(tilt) <= 2 and load >= 0.8 and not wall, "unsupported")
    return ok(err, seated=True)


def PICK05(contact, distances, offsets):
    require(
        len(contact) == len(distances) == len(offsets) >= 3
        and not any(contact)
        and min(distances) > 0
        and distances[-1] >= 10
        and max(map(abs, offsets)) <= 0.5,
        "recontact",
    )
    return ok(distances[-1], released=True)


def PICK06(item, from_slot, to_slot, spots, load, grip):
    require(
        spots[from_slot] == "empty"
        and spots[to_slot] == item
        and list(spots.values()).count(item) == 1
        and 0.9 <= load <= 1.1
        and not grip,
        "custody",
    )
    return ok(load, owner=to_slot, item=item)


def PICK07(tabs, weight, tilt, gap, withdrawn):
    require(
        withdrawn
        and gap >= 1
        and abs(tilt) <= 2
        and weight > 0
        and len(tabs) == 2
        and min(tabs) >= 0.25 * weight
        and abs(sum(tabs) - weight) <= 0.1 * weight,
        "hook",
    )
    return ok(min(tabs), supported=True)


def PICK08(stack, target, item, other_layers, heights, max_height, tilt):
    require(
        stack[-1] == item
        and other_layers == stack[:-1]
        and item not in target
        and abs(tilt) <= 2,
        "stack",
    )
    h = sum(heights[i] for i in target + [item])
    require(h <= max_height, "height")
    return ok(h, source=other_layers, destination=target + [item])


def DOCK01(reads, reference):
    require(len(reads) >= 3, "marks")
    center = [median(axis) for axis in zip(*reads, strict=True)]
    require(
        sum(dist(row, center) <= 0.2 for row in reads) >= 2
        and dist(center, reference) <= 2,
        "registration",
    )
    return ok(dist(center, reference), center=center)


def DOCK02(depth, force, dt, goal, wall):
    require(
        0 < dt <= 0.05
        and len(force) == len(depth) >= 3
        and not wall
        and max(map(abs, force)) <= 5
        and max(depth) <= goal + 0.2,
        "contact",
    )
    dwell = 0
    for z in depth:
        dwell = dwell + dt if abs(z - goal) <= 0.2 else 0
    require(dwell >= 0.1, "dwell")
    return ok(dwell, inserted=True)


def DOCK03(depth, force, retreat):
    require(
        retreat
        and len(force) == len(depth) >= 3
        and depth[-1] < 0
        and all(a >= b for a, b in zip(depth, depth[1:]))
        and max(map(abs, force)) <= 5,
        "withdraw",
    )
    require(all(abs(f) < 0.2 for z, f in zip(depth, force) if z <= 0), "binding")
    return ok(-depth[-1], clear=True)


def DOCK04(tool, slot, free, support_at, unlock_at, scan, wrist):
    require(
        free and 0 < support_at < unlock_at and scan == tool and wrist == "empty",
        "retain",
    )
    return ok(unlock_at - support_at, returned=tool, slot=slot)


def DOCK05(request, observed, lock, version):
    require(request == observed and lock == [1, 1] and version, "tool")
    return ok(len(lock), mounted=observed, version=version)


def DOCK06(wrist, tip, nominal, calibration, current):
    offset = [a - b for a, b in zip(tip, wrist, strict=True)]
    err = dist(nominal, offset)
    require(calibration == current and err <= 0.3, "tcp")
    return ok(err, offset=offset)


def travel(reads, limit, force, span, opening):
    require(
        len(reads) == len(force) >= 3 and max(map(abs, force)) <= 12 and limit, "travel"
    )
    seq = reads if opening else reads[::-1]
    require(
        abs(seq[0]) < 0.5
        and abs(seq[-1] - span) < 0.5
        and all(a <= b for a, b in zip(seq, seq[1:])),
        "limit",
    )
    return abs(reads[-1] - reads[0])


def OPEN01(reads, limit, force, span, unlocked, delay):
    require(unlocked and 0 <= delay <= 1, "locked")
    return ok(travel(reads, limit, force, span, True), door="open")


def OPEN02(reads, limit, force, span, door):
    require(door == "open", "door")
    return ok(travel(reads, limit, force, span, True), drawer="out")


def OPEN03(reads, limit, force, span, clear):
    require(clear, "occupied")
    return ok(travel(reads, limit, force, span, False), drawer="in")


def OPEN04(reads, limit, force, span, drawer, locked):
    require(drawer == "in" and locked, "relock")
    return ok(travel(reads, limit, force, span, False), door="closed", locked=True)


def OPEN05(angles, force, retracted):
    require(
        len(angles) >= 3
        and retracted
        and min(angles[-2:]) >= 90
        and abs(angles[-1] - angles[-2]) < 3
        and max(force) <= 6,
        "fall",
    )
    return ok(angles[-1], lid="open")


def OPEN06(angles, force, latch):
    require(
        len(angles) >= 3
        and latch
        and max(map(abs, angles[-2:])) < 2
        and max(force) <= 6
        and force[-1] == 0,
        "rebound",
    )
    return ok(angles[-1], lid="closed")


def OPEN07(lid, scans, offsets, seats):
    require(
        scans == [lid, lid]
        and seats == ["buffer", "plate"]
        and len(offsets) == 2
        and max(map(abs, offsets)) <= 0.5,
        "lid",
    )
    return ok(max(map(abs, offsets)), returned=lid)


def OPEN08(cap, scan, angle, torque, aligned):
    require(
        scan == cap
        and aligned
        and len(angle) == len(torque) >= 3
        and max(map(abs, torque)) <= 0.4,
        "jam",
    )
    require(
        min(angle) <= -180 and abs(angle[-1]) <= 2 and 0.1 <= torque[-1] <= 0.3,
        "thread",
    )
    return ok(max(map(abs, torque)), closed=cap)


def OPEN09(region, covered, after, film, receipt):
    require(
        region
        and set(covered) == set(region)
        and not set(after).intersection(region)
        and receipt == film,
        "film",
    )
    return ok(len(set(covered)), discarded=film)
