TRIES = 6


def dock(station):
    for _ in range(TRIES):
        pose = yield ("NAV01", station)
        if pose != "busy":
            break
    else:
        return False
    for _ in range(TRIES):
        pose = yield ("NAV02", max(-12, min(12, pose["dx"])))
        if pose["locked"]:
            return (yield ("ID01",)) == station
    return False


def transfer(item):
    for _ in range(TRIES):
        code = yield ("ID02",)
        if code is not None:
            break
    if code != item or not (yield ("ID03",)):
        return False
    for step in range(1, 7):
        yield (f"PICK0{step}",)
    return True


def visit(station, item):
    return (yield from dock(station)) and (yield from transfer(item))


def depart():
    yield ("NAV03",)
    yield ("NAV04",)


def service(name, item, key):
    if (yield ("DEV01", name)) != key:
        return False
    for _ in range(TRIES):
        receipt = yield ("DEV02", key)
        if receipt is not None:
            break
    if receipt != key:
        return False
    yield ("LOG02", key)
    for _ in range(TRIES):
        if (yield ("DEV03",)):
            return (yield from transfer(item))
    return False


def run(job):
    item, source = job["item"], job["source"]
    yield ("PLAN01",)
    yield ("PLAN02",)
    if not (yield from visit(source, item)):
        yield ("ERR01",)
        return
    done = {}
    needs = job["needs"]
    while len(done) < len(needs):
        ready = [s for s in needs if s not in done and set(needs[s]) <= done.keys()]
        if not ready or not job["ports"][ready[0]]:
            yield ("ERR01",)
            return
        name = ready[0]
        key = item + "/" + name
        yield from depart()
        if not (yield from visit(job["ports"][name][0], item)):
            yield ("ERR01",)
            return
        if not (yield from service(name, item, key)):
            yield ("ERR01",)
            return
        done[name] = key
    yield from depart()
    if not (yield from visit(source, item)):
        yield ("ERR01",)
        return
    yield ("LOG01",)
    for key in done.values():
        for _ in range(TRIES):
            if (yield ("LOG03", key)):
                break
        else:
            yield ("ERR01",)
            return
    yield ("LOG04",)
