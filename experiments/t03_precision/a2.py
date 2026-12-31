from panel import read


def control(goal, reversible):
    last = previous = 0
    gain = None
    removed = False

    def step(image):
        nonlocal last, previous, gain, removed
        seen = read(image)
        if seen == "wait":
            return 0
        if seen == "reject":
            return "reject"
        error = goal - seen
        if abs(error) <= goal // 500 - 500:
            return "accept"
        if error < 0:
            if not reversible or removed:
                return "reject"
            removed = True
            last = 0
            return error
        if last > 1500 and seen - previous > last * 0.3:
            estimate = (seen - previous) / last
            gain = min(1.9, max(0.36, estimate))
        if gain is None:
            request = 0.71 * error
        else:
            fraction = 0.85 if reversible or error < goal * 0.03 else 0.69
            request = fraction * error / gain
        previous = seen
        last = round(request)
        return last

    return step
