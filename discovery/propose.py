"""Isolated optimizer. Input contains only previous settings and aggregate ranks."""


def propose(history):
    if not history:
        return 20
    if len(history) == 1:
        return 26
    best, _ = max(history, key=lambda trial: trial[1])
    tried = {mm for mm, _ in history}
    # Continue an improvement, then refine on a smaller grid.
    for step in (6, 3, 1):
        for mm in (best + step, best - step):
            if 14 <= mm <= 32 and mm not in tried:
                return mm
    raise ValueError("Search exhausted")
