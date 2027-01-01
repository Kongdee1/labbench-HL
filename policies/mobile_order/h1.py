TRIES = 6


def dock(ports):
    for station in ports:
        pose = yield ("NAV01", station)
        if pose == "busy":
            continue
        for _ in range(TRIES):
            pose = yield ("NAV02", max(-12, min(12, pose["dx"])))
            if pose["locked"]:
                if (yield ("ID01",)) == station:
                    return station
                return None
        return None


def identify(item):
    for _ in range(TRIES):
        code = yield ("ID02",)
        if code is not None:
            return code == item
    return False


def transfer(item):
    if not (yield from identify(item)) or not (yield ("ID03",)):
        return False
    for step in range(1, 7):
        yield (f"PICK0{step}",)
    return True


def depart():
    yield ("NAV03",)
    yield ("NAV04",)


def service(station, name, item, key):
    ack = yield ("DEV01", name)
    if ack is None:
        if (yield ("ID01",)) != station or not (yield from identify(item)):
            return False
    elif ack != key:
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
    item, home = job["item"], [job["source"]]
    yield ("PLAN01",)
    yield ("PLAN02",)
    if (yield from dock(home)) is None or not (yield from transfer(item)):
        yield ("ERR01",)
        return
    done = {}
    needs = job["needs"]
    while len(done) < len(needs):
        ready = [s for s in needs if s not in done and set(needs[s]) <= done.keys()]
        if not ready:
            yield ("ERR01",)
            return
        name = ready[0]
        key = item + "/" + name
        yield from depart()
        station = yield from dock(job["ports"][name])
        if station is None or not (yield from transfer(item)):
            yield ("ERR01",)
            return
        if not (yield from service(station, name, item, key)):
            yield ("ERR01",)
            return
        done[name] = key
    yield from depart()
    if (yield from dock(home)) is None or not (yield from transfer(item)):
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
