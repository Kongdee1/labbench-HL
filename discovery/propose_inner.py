"""Search the fraction of columns supporting a stripe, using aggregate ranks only."""


def propose(history):
    if len(history) < 2:
        return (90, 55)[len(history)]
    # If the moderate requirement lost any tasks, try a wider bridge.
    # Otherwise check an intermediate threshold for stronger selectivity.
    return 35 if history[1][1][0] < 12 else 75
