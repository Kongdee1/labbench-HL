from panel import read


def control(goal, reversible):
    previous = last = 0
    gain = None
    removed = False
    moved = 0

    def step(image):
        nonlocal previous, last, removed, gain, moved
        seen = read(image)
        if seen == "wait":
            return 0
        if seen == "reject":
            return "reject"
        gap = goal - seen
        if abs(gap) <= min(550, goal // 500 - 500):
            return "accept"
        if gap < 0:
            if not reversible or removed:
                return "reject"
            removed = True
            last = 0
            return gap

        # Do not mistake a bridge or the final quantized pulse for low flow.
        delta = seen - previous
        if last > 1500 and delta > last * 0.3:
            moved += 1
            estimate = max(0.36, min(1.9, delta / last))
            if gain and abs(estimate / gain - 1) < 0.10:
                gain = 0.55 * gain + 0.45 * estimate
            else:
                gain = estimate

        # Use a reserve before an irreversible addition. Close the last gap
        # with a smaller reserve after several measured responses.
        if gain is None:
            request = gap * 0.71
        elif reversible:
            request = 0.92 * gap / gain
        else:
            fraction = 0.69 if moved < 4 and gap > goal * 0.006 else 0.89
            request = fraction * gap / gain
        previous = seen
        last = round(request)
        return last

    return step
