"""Use only per-condition aggregate ranks, never seeds or traces."""


def propose(history):
    ablations = [[1, 0], [0, 55], [1, 55]]
    if len(history) < len(ablations):
        return ablations[len(history)]
    # Refine the weaker channel of the combined detector. Prioritize
    # color on ties because it affects both targets.
    scores = history[-1][1]
    if scores["contrast35"] <= scores["teal26"]:
        return [2, 55]
    return [1, 80]
