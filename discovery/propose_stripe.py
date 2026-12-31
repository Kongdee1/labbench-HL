"""Column support ablation at the R2 height, then a local height search."""


def propose(history):
    if not history:
        return [26, 55]
    if len(history) == 1:
        return [26, 85]
    (height, support), _ = max(history, key=lambda row: row[1])
    if len(history) == 2:
        return [23, support]
    return [20 if height == 23 else 29, support]
