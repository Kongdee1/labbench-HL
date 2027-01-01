"""Reconcile an uncertain receipt by reading its authoritative record, never retry a move."""


def decide(expected, packet, attempt):
    if expected == packet:
        return "continue"
    if attempt >= 2:
        return "hold"
    if packet is None:
        return "query"
    # Conflicting identities are quarantined, not replaced by a later positive response.
    identity = ("order", "station", "item", "box", "model")
    if any(packet.get(k) != expected[k] for k in identity):
        return "hold"
    if (
        packet.get("sequence") != expected["sequence"]
        or packet.get("fresh") is not True
    ):
        return "query"
    return "hold"
