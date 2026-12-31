from panel import read


def fixed(goal, reversible, fraction=None):
    started = False
    removed = False

    def step(image):
        nonlocal started, removed
        seen = read(image)
        if seen == "wait":
            return 0
        if seen == "reject":
            return "reject"
        if not started:
            started = True
            return goal if fraction is None else round(goal * fraction)
        error = goal - seen
        if abs(error) <= goal // 500 - 200:
            return "accept"
        if fraction is None:
            return "reject"
        if error < 0:
            if not reversible or removed:
                return "reject"
            removed = True
            return error
        return round(fraction * error)

    return step
