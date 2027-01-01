"""Closed, inert classroom inventory. Volumes are integer tokens denominated in µL."""

from collections import Counter
import json
from pathlib import Path
from hashlib import sha256

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "library/assemblies/pcr-v1.json"
KIT = json.loads(SOURCE.read_text())
STOCK = {s["id"]: s for s in KIT["stocks"]}
ROLES = KIT["lanes"][1:]


def digest(obj):
    return sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


class Hold(Exception):
    pass


def require(ok, reason):
    if not ok:
        raise Hold(reason)


class Ledger:
    def __init__(self, order, arrangement):
        self.order = order
        self.cells = {"stock-" + k: Counter({k: r["box_ul"]}) for k, r in STOCK.items()}
        self.capacities = {key: sum(val.values()) for key, val in self.cells.items()}
        self.sealed = set(self.cells)
        self.labels = {}
        self.ep = {k: f"EP{i+1}" for i, k in enumerate(arrangement)}
        self.tubes = {k: f"P{i+1}" for i, k in enumerate(ROLES)}
        self.supplies = Counter(KIT["consumables"])
        self.tips = []
        self.active = None
        self.entries = []

    def take(self, kind):
        require(self.supplies[kind] > 0, "empty_" + kind)
        self.supplies[kind] -= 1

    def issue(self, kind, name, source):
        require(name not in self.cells, "duplicate")
        if kind == "gel_pack":
            self.take(kind)
            for pos in range(1, 6):
                self.cells[f"G{pos}"] = Counter()
                self.capacities[f"G{pos}"] = KIT["load_ul"]
            return
        require(
            source in STOCK
            and (
                (kind == "ep15" and self.ep.get(source) == name)
                or (kind == "pcr200" and self.tubes.get(source) == name)
            ),
            "container",
        )
        self.take(kind)
        self.cells[name] = Counter()
        self.capacities[name] = 1500 if kind == "ep15" else 200
        self.labels[name] = source

    def reserve(self, kind, idx):
        require(self.active is None, "tip_reuse")
        token = f"{self.order}-T{idx:02}"
        require(token not in self.tips, "tip_reuse")
        require(kind in ("large_tips", "small_tips"), "tip_type")
        self.take(kind)
        self.active = token
        self.tip_kind = kind

    def move(self, source, dest, amount):
        require(
            self.active is not None
            and source != dest
            and source in self.cells
            and dest in self.cells,
            "transfer",
        )
        require(source not in self.sealed and dest not in self.sealed, "cap")
        require(
            type(amount) is int
            and (
                2 <= amount <= 20
                if self.tip_kind == "small_tips"
                else 20 <= amount <= 200
            ),
            "tip_range",
        )
        src = self.cells[source]
        target = self.cells[dest]
        require(
            amount > 0
            and sum(src.values()) >= amount
            and sum(target.values()) + amount <= self.capacities[dest],
            "volume",
        )
        if source.startswith("stock-"):
            role = source[6:]
            require(
                self.ep[role] == dest
                and not target
                and amount == STOCK[role]["portion_ul"],
                "source",
            )
        elif dest.startswith("P"):
            role = self.labels[source]
            require(
                source == self.ep[role]
                and amount
                == KIT["reaction_ul"].get(role, KIT["reaction_ul"]["template"]),
                "dose",
            )
            require(
                role in ("MM", "PM", self.labels[dest]) and role not in target,
                "tube_id",
            )
        elif dest.startswith("G"):
            role = self.labels[source]
            require(
                source == (self.ep["L"] if role == "L" else self.tubes.get(role))
                and amount == KIT["load_ul"],
                "load",
            )
            require(KIT["lanes"][int(dest[1]) - 1] == role and not target, "lane")
        else:
            raise Hold("route")
        # Keep the mixed product intact as one token type after the simulated cycle.
        require(len(src) == 1, "unprocessed")
        tag = next(iter(src))
        src[tag] -= amount
        target[tag] += amount
        self.entries.append(
            dict(src=source, dst=dest, ul=amount, tag=tag, tip=self.active)
        )
        self.tips.append(self.active)
        self.active = None

    def validate_rack(self):
        for role, name in self.tubes.items():
            require(name in self.sealed and self.labels[name] == role, "seal")
            require(
                self.cells[name] == Counter(MM=15, PM=10, **{role: 5}), "composition"
            )

    def finish_cycle(self):
        self.validate_rack()
        for role, key in self.tubes.items():
            self.cells[key] = Counter({role: sum(self.cells[key].values())})

    def report(self):
        return dict(
            remaining={k: dict(v) for k, v in self.cells.items()},
            sealed=sorted(self.sealed),
            supplies=dict(self.supplies),
            tips=self.tips,
            entries=self.entries,
            ep=self.ep,
            tubes=self.tubes,
        )
