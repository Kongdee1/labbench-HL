from panel import read


def control(goal, reversible):
    previous = last = 0
    gain = None
    removed = False
    moved = attempts = 0

    def step(image):
        nonlocal previous, last, removed, gain, moved, attempts
        seen = read(image)
        if seen == "wait":
            return 0
        if seen == "reject":
            return "reject"
        gap = goal - seen
        # Preserve the measurement margin but do not reject a compliant
        # observation just because there is no correction left.
        limit = goal // 500 - 500
        if not removed and attempts < 8 and gap > 0:
            limit = min(500, limit)
        if abs(gap) <= limit:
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
            request = (0.79 if gap > goal * 0.06 else 0.94) * gap / gain
        else:
            fraction = 0.68 if moved < 4 and gap > goal * 0.006 else 0.89
            if moved < attempts or attempts >= 6:
                fraction = 0.87
            request = fraction * gap / gain
        attempts += 1
        previous = seen
        last = round(request)
        return last

    return step
