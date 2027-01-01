"""First-pass policies. Inputs are observation packets and order limits only."""


def weigh(packets, item, target):
    a, b = packets
    if any(
        not p["tare_clear"] or p["contact"] or p["item"] != item or p["overload"]
        for p in packets
    ):
        return None
    net = [p["gross"][-1] - p["tare"][-1] for p in (a, b)]
    return net if all(abs(x - target) <= 10 for x in net) else None


def unlock(wait_s, ack):
    return "move" if ack else "hold"


def drive(t, span, position, at_limit, previous):
    if t < span / 80:
        return "move"
    return "done" if at_limit and abs(position - span) < 0.5 else "hold"


def register(before, scans, dest, source):
    now = scans[0]
    if now is None or now["occupied"] != [source] or now["reserved"]:
        return False
    return now["xy"].keys() == before.keys() and all(
        abs(a - b) < 1 for k in before for a, b in zip(now["xy"][k], before[k])
    )
