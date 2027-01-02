"""一单三杯依次搬运。注入故障的那一杯必须让整单停下，后面的杯子不再动。

另核对到站复称真的做了：凡是报完成的杯子，松爪之后终点秤上带杯的读数必须不为零次。
"""

import json
import sys
from pathlib import Path

from .plant import Carry, Port
from .run import EXPECT, SETS

HERE = Path(__file__).parent


class Watched(Carry):
    weighed = 0

    def read(self, station):
        if station == "to" and self.on["to"] == "cup":
            self.weighed += 1
        return super().read(station)


def order(seed, fault="normal", at=None, which="learned"):
    at = seed % 3 if at is None else at
    cups = []
    for i in range(3):
        plant = Watched(seed * 3 + i, fault if i == at else "normal")
        status, value, reason = SETS[which](Port(plant))
        good = status == "done" and not plant.damage and plant.truth(value)
        cups.append({"status": status, "good": good, "reason": plant.damage or reason, "reweighs": plant.weighed,
                     "seconds": plant.seconds})
        if status != "done" or plant.damage:
            break
    closed = len(cups) == 3 and all(c["status"] == "done" for c in cups) and not any(
        c["reason"] for c in cups)
    return {"closed": closed, "false_close": closed and not all(c["good"] for c in cups), "fault": fault, "at": at,
            "reached": len(cups) > at, "unweighed": sum(c["status"] == "done" and not c["reweighs"] for c in cups),
            "stop": "" if closed else cups[-1]["reason"], "cup": len(cups) - 1,
            "seconds": round(sum(c["seconds"] for c in cups), 1)}


def main(start, normal=200, each=20):
    out = {"start": start}
    for which in ("fixed", "learned"):
        rows = [order(s, which=which) for s in range(start, start + normal)]
        faults = [c for c, want in EXPECT.items() if want == "stop"]
        bad = [order(start + 10_000 + i * each + k, c, which=which) for i, c in enumerate(faults) for k in range(each)]
        hit = [r for r in bad if r["reached"]]
        out[which] = {
            "normal_closed": sum(r["closed"] for r in rows), "normal": len(rows),
            "normal_seconds": round(sum(r["seconds"] for r in rows if r["closed"]) / max(1, sum(r["closed"] for r in rows)), 1),
            "fault_orders": len(bad), "fault_reached": len(hit), "fault_closed": sum(r["closed"] for r in bad),
            "stopped_at_fault_cup": sum(not r["closed"] and r["cup"] == r["at"] for r in hit),
            "false_close": sum(r["false_close"] for r in rows + bad), "unweighed": sum(r["unweighed"] for r in rows + bad)}
    return out


if __name__ == "__main__":
    result = main(int(sys.argv[1]), *(int(a) for a in sys.argv[2:4]))
    if len(sys.argv) > 4:
        (HERE / sys.argv[4]).write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))
