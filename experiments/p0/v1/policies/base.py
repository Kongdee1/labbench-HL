"""First reply only. Fixed nominal tool path."""


def decide(expected, packet, attempt):
    return "continue" if packet == expected else "hold"


def register(readings):
    return (0.0, 0.0)
