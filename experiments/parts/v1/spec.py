"""Read part geometry and simulation values from the library. No value is written here.

Every number a model uses comes from library/parts/lab-v1*.json and keeps its source, so a
result can say which of its inputs were measured, taken from a datasheet, derived or assumed.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PARTS = ROOT / "library/parts/lab-v1.json"
VALUES = ROOT / "library/parts/lab-v1-sim.json"


def load():
    return json.loads(PARTS.read_text())["items"], json.loads(VALUES.read_text())["parameters"]


class Spec:
    """Values taken by key, remembering what was taken and how good it was."""

    def __init__(self):
        self.parts, self.values = load()
        self.used = {}

    def part(self, name):
        if name not in self.parts:
            raise KeyError(f"not in the library: {name}")
        return self.parts[name]

    def get(self, key, pick="mid"):
        if key not in self.values:
            raise KeyError(f"not in the library: {key}")
        entry = self.values[key]
        if "value" in entry:
            number = entry["value"]
        else:
            low, high = entry["range"]
            number = {"low": low, "high": high, "mid": (low + high) / 2}[pick]
        self.used[key] = entry["source"]
        return float(number)

    def provenance(self):
        kinds = {}
        for key, source in sorted(self.used.items()):
            kinds.setdefault(source, []).append(key)
        return kinds

    def assumed(self):
        return sorted(k for k, s in self.used.items() if s == "assumed")
