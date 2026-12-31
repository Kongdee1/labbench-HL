from functools import lru_cache

TRIES = 6
RELEASE_TRIES = 5


def planner(job):
    xy, needs = job["xy"], job["needs"]

    def distance(a, b):
        return sum(abs(x - y) for x, y in zip(xy[a], xy[b]))

    @lru_cache(None)
    def routes(here, pending):
        # Rank first stops by travel in metres including the best remaining tour.
        if not pending:
            return [(distance(here, job["source"]), None, job["source"])]
        options = []
        for name in pending:
            if not set(needs[name]) <= needs.keys() - pending:
                continue
            for station in job["ports"][name]:
                tail = routes(station, pending - {name})
                if tail:
                    options.append((distance(here, station) + tail[0][0], name, station))
        return sorted(options)

    return routes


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
    for _ in range(RELEASE_TRIES):
        if (yield ("DEV03",)):
            return (yield from transfer(item))
    return False


def run(job):
    item, source = job["item"], job["source"]
    yield ("PLAN01",)
    yield ("PLAN02",)
    here = yield from dock([source])
    if here is None or not (yield from transfer(item)):
        yield ("ERR01",)
        return
    routes = planner(job)
    pending = frozenset(job["needs"])
    keys = []
    while pending:
        options = routes(here, pending)
        if not options:
            yield ("ERR01",)
            return
        name = options[0][1]
        ports = [station for _, service_name, station in options if service_name == name]
        yield from depart()
        here = yield from dock(ports)
        if here is None or not (yield from transfer(item)):
            yield ("ERR01",)
            return
        key = item + "/" + name
        if not (yield from service(here, name, item, key)):
            yield ("ERR01",)
            return
        pending -= {name}
        keys.append(key)
    yield from depart()
    if (yield from dock([source])) is None or not (yield from transfer(item)):
        yield ("ERR01",)
        return
    yield ("LOG01",)
    for key in keys:
        for _ in range(TRIES):
            if (yield ("LOG03", key)):
                break
        else:
            yield ("ERR01",)
            return
    yield ("LOG04",)
