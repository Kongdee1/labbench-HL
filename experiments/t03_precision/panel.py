"""Instrument calibration and recognition. Input: packed 76 x 60 RGB bytes."""


def read(rgb):
    green = rgb[1::3]
    start = next(i for i, v in enumerate(green) if v > 120)
    if green[start + 29] < 120:
        return "reject"
    if green[start + 14] < 120:
        return "wait"
    masks = (63, 6, 91, 79, 102, 109, 125, 7, 127, 111)
    points = (4, 3 * 76 + 7, 9 * 76 + 7, 11 * 76 + 4, 9 * 76, 3 * 76, 6 * 76 + 4)
    values = []
    for row in range(3):
        total = 0
        for col in range(5):
            pos = start + (5 + 16 * row) * 76 + 11 * col
            code = sum(
                1 << i for i, point in enumerate(points) if green[pos + point] > 120
            )
            if code not in masks:
                return "reject"
            total = total * 10 + masks.index(code)
        values.append(total * 100)
    if max(values) - min(values) > 800:
        return "reject"
    return sorted(values)[1]
