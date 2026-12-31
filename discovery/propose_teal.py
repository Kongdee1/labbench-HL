"""Search the teal detector with only paired aggregate scores."""


def propose(history):
    # Paired ablation at the same projection height.
    if not history:
        return [20, 10]
    if len(history) == 1:
        return [20, 0]
    (height, gap), _ = max(history, key=lambda trial: trial[1])
    if len(history) == 2:
        return [height + 6, gap]
    # Continue upwards if the higher plane won, otherwise test the opposite side.
    return [height + 3 if height > 20 else height - 6, gap]
