from panel import read


def control(goal, reversible):
    last = previous = 0
    gain = 1.0
    removed = False

    def step(image):
        nonlocal last, previous, gain, removed
        seen = read(image)
        if seen == "wait":
            return 0
        if seen == "reject":
            return "reject"
        remaining = goal - seen
        if abs(remaining) <= goal // 500 - 200:
            return "accept"
        if remaining < 0:
            if not reversible or removed:
                return "reject"
            removed = True
            last = 0
            return remaining
        if last > 1000 and seen > previous:
            gain = min(1.8, max(0.4, (seen - previous) / last))
        scale = 0.7 if not last else 0.91
        previous = seen
        last = round(remaining * scale / gain)
        return last

    return step
