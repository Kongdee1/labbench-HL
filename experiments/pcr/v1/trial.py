"""One immutable educational job. Mobile motion uses the unchanged MO4 2 ms plant."""

from random import Random
from hashlib import sha256
import mujoco as mj
from ...mobile_order.v4.world import World
from ...mobile_order.v4.model import Y
from ...mobile_order.v4.room import inspect_box
from .ledger import KIT, STOCK, ROLES, Ledger, require, Hold, digest
from . import optics

CASES = (
    "normal",
    "restart",
    "cold",
    "wrong_stock",
    "missing_tip",
    "wrong_tube",
    "lid",
    "no_permit",
    "swap_lane",
    "weak_control",
    "wrong_ack",
)
LAYOUT = (("pad0", True), ("pad1", True), ("pad3", True))
SITES = ("F101", "W202", "T303", "G304")


class Trial:
    def __init__(self, seed, scene, record=False):
        if scene not in CASES:
            raise ValueError(scene)
        self.seed = seed
        self.scene = scene
        self.order = f"PCR01-{seed}"
        rng = Random(seed)
        order = list(STOCK)[:-1]
        rng.shuffle(order)
        self.delay = [rng.randrange(61) for i in range(3)]
        self.ledger = Ledger(self.order, order + ["L"])
        self.w = World(LAYOUT, record)
        self.w.photos = []
        self.status = "pending"
        self.run_id = None
        self.snapshot = None
        self.result = None
        self.pixels = None
        self.receipt = None
        self.device = "idle"
        self.acquisitions = {}

    def activity(self, event, station, steps=150, **data):
        self.w.tick(event, station=station, duration=steps, **data)
        yield from self.w.wait(steps)

    def issue(self, kind, name, role, site):
        self.ledger.issue(kind, name, role)
        yield from self.activity("tube", site, 180, kind=kind, vessel=name, role=role)

    def dispense(self, src, dst, ul, site):
        book = self.ledger
        idx = len(book.entries) + 1
        if self.scene == "missing_tip" and idx == 10:
            self.w.tick("tip_absent", station=site, slot=idx)
            raise Hold("tip_absent")
        kind = "large_tips" if ul > 20 else "small_tips"
        book.reserve(kind, idx)
        token = book.active
        fields = dict(src=src, dst=dst, ul=ul, tip=token)
        yield from self.activity("tip_pick", site, 90, **fields)
        yield from self.activity("aspirate", site, 175, **fields)
        book.move(src, dst, ul)
        yield from self.activity("dispense", site, 175, **fields)
        yield from self.activity("eject", site, 85, **fields)

    def cold(self):
        b = self.ledger
        yield from self.activity(
            "check_stock", "F101", 180, order=self.order, verified=self.scene != "cold"
        )
        require(KIT["cold"] == "freezer" and self.scene != "cold", "cold_unverified")
        for zone in ("F101", "G304"):
            ids = [key for key in b.ep if STOCK[key]["area"] == zone]
            yield from self.activity("drawer_open", zone, 220)
            for k in ids:
                observed = "B" if self.scene == "wrong_stock" and k == "A" else k
                yield from self.activity(
                    "vial_scan", zone, 95, expected=k, observed=observed
                )
                require(observed == k, "vial_identity")
                yield from self.issue("ep15", b.ep[k], k, zone)
            yield from self.activity("drawer_closed", zone)
            yield from self.activity("condition", zone, 240)
            yield from self.activity("collect", zone, 160)
            for k in ids:
                src = "stock-" + k
                b.sealed.remove(src)
                yield from self.activity("uncap", zone, 90, vessel=src)
                yield from self.dispense(src, b.ep[k], STOCK[k]["portion_ul"], zone)
                b.sealed.update((src, b.ep[k]))
                yield from self.activity("recap", zone, 115, vessel=b.ep[k], stock=src)
            yield from self.activity("stock_return", zone, 200)
        for k, p in b.tubes.items():
            yield from self.issue("pcr200", p, k, "W202")
        b.sealed.update(b.tubes.values())
        yield from self.activity("pack", "W202", 150)

    def take(self, i, site, load, to):
        w = self.w
        yield from w.motion(i, x=0, y=Y)
        code = inspect_box(w, self.renderer, i, load)
        require(code == f"B{load+1:08x}" and w.docks[i] == site, "carrier_id")
        yield from w.transfer(i, load, to)

    def fetch(self, i):
        w = self.w
        site = (0, 1, 3)[i]
        yield from w.wait(self.delay[i])
        yield from w.drive(i, site)
        yield from self.take(i, site, i, ("nest0", "nest1", "side2")[i])
        if i != 0:
            yield from w.drive(i, -1)

    def supply(self):
        w = self.w
        yield from w.drive(0, 1)
        yield from w.transfer(0, 0, "pad1")
        yield from w.drive(0, -1)
        yield from w.drive(1, 1)

    def setup(self):
        w, b = self.w, self.ledger
        require(w.docks[1] == 1 and w.seats == ["pad1", "nest1", "side2"], "stage")
        yield from self.activity("setup", "W202", 150)
        for name in b.tubes.values():
            b.sealed.remove(name)
        for k in ("MM", "PM", *ROLES):
            src = b.ep[k]
            b.sealed.remove(src)
            yield from self.activity("uncap", "W202", 100, vessel=src)
            for role, p in b.tubes.items():
                if k not in ("MM", "PM", role):
                    continue
                actual = "P2" if self.scene == "wrong_tube" and k == "A" else p
                yield from self.activity(
                    "well_scan", "W202", 90, vessel=actual, expected=role
                )
                require(b.labels[actual] == role, "tube_identity")
                yield from self.dispense(
                    src,
                    actual,
                    KIT["reaction_ul"].get(k, KIT["reaction_ul"]["template"]),
                    "W202",
                )
            b.sealed.add(src)
            yield from self.activity("recap", "W202", 90, vessel=src)
        for p in b.tubes.values():
            locked = self.scene != "lid" or p != "P3"
            yield from self.activity("seal", "W202", 110, vessel=p, locked=locked)
            if locked:
                b.sealed.add(p)
        b.validate_rack()
        yield from self.activity("mix", "W202", 340)
        yield from self.activity("collect", "W202", 230)
        yield from self.activity("sealed_rack", "W202", 110)

    def return_stock(self):
        w = self.w
        yield from w.drive(0, 1)
        yield from self.take(0, 1, 0, "nest0")
        yield from w.drive(0, 0)
        yield from w.transfer(0, 0, "pad0")
        yield from self.activity("residual_hold", "F101", 140)
        yield from w.drive(0, -1)

    def load_thermal(self):
        w = self.w
        yield from w.drive(1, 2)
        yield from w.transfer(1, 1, "pad2")
        yield from w.drive(1, -1)

    def cycle(self):
        w = self.w
        require(
            w.seats[1] == "pad2"
            and w.support[1] <= w.contacts
            and self.device == "idle",
            "cycler_gate",
        )
        self.ledger.validate_rack()
        self.snapshot = digest(
            {p: dict(self.ledger.cells[p]) for p in self.ledger.tubes.values()}
        )
        action = self.order + "-TC"
        require(action not in self.acquisitions, "replayed")
        self.device = "locked"
        yield from self.activity("lock", "T303", 240)
        self.run_id = digest([action, self.snapshot])[:18]
        self.acquisitions[action] = self.run_id
        yield from self.activity(
            "start", "T303", 140, run=self.run_id, bind=self.snapshot
        )
        if self.scene == "restart":
            yield from self.activity("disconnected", "T303", 450)
            previous = self.acquisitions.get(action)
            require(previous == self.run_id, "unknown_run")
            yield from self.activity("recover", "T303", 160, run=previous)
        # Device time is compressed. No temperature controller, sequence or equipment commands.
        for n in range(KIT["display_cycles"]):
            yield from self.activity("cycle", "T303", 125, cycle=n + 1)
        yield from self.activity("complete", "T303", 200, run=self.run_id)
        require(self.scene != "no_permit", "no_release")
        self.ledger.finish_cycle()
        self.device = "released"
        yield from self.activity("permit", "T303", 190, run=self.run_id)

    def post(self):
        w, b = self.w, self.ledger
        require(self.device == "released" and w.seats[1] == "pad2", "no_release")
        yield from w.drive(2, 2)
        yield from self.take(2, 2, 1, "nest2")
        self.device = "idle"
        yield from w.drive(2, 3)
        yield from w.transfer(2, 1, "pad3")
        require(w.seats == ["pad0", "pad3", "side2"], "post_route")
        b.issue("gel_pack", "gel", "G304")
        yield from self.activity("gel_pack", "G304", 280)
        order = KIT["lanes"]
        for n, role in enumerate(order, 1):
            src = b.ep["L"] if role == "L" else b.tubes[role]
            actual = "P2" if self.scene == "swap_lane" and n == 2 else src
            yield from self.activity(
                "lane_scan", "G304", 120, vessel=actual, lane=n, expected=role
            )
            require(b.labels[actual] == role, "lane_identity")
            b.sealed.remove(actual)
            yield from self.activity("uncap", "G304", 90, vessel=actual)
            yield from self.dispense(actual, f"G{n}", KIT["load_ul"], "G304")
            b.sealed.add(actual)
            yield from self.activity("recap", "G304", 90, vessel=actual)
        yield from self.activity("gel_run", "G304", 2200)
        ids = [next(iter(b.cells[f"G{n}"])) for n in range(1, 6)]
        self.pixels = optics.phantom(
            self.seed, ids, "H" if self.scene == "weak_control" else None
        )
        raw = sha256(self.pixels.tobytes()).hexdigest()
        yield from self.activity("image", "G304", 180, raw=raw)
        try:
            self.result = optics.read(optics.profiles(self.pixels))
        except ValueError as exc:
            raise Hold("gel_" + str(exc)) from exc
        yield from self.activity("classify", "G304", 200, bp=self.result["bp"])
        yield from self.take(2, 3, 1, "nest2")
        yield from w.drive(2, -1)
        yield from self.activity("post_store", "G304", 180)
        key = digest([self.order, self.run_id, raw, self.result, order, b.entries])
        ack = "other-order" if self.scene == "wrong_ack" else key
        yield from self.activity("ack", "G304", 90, receipt=ack)
        require(ack == key, "receipt")
        self.receipt = key
        self.status = "closed"
        w.tick("closed", station="G304", order=self.order, receipt=key)

    def play(self):
        w = self.w

        def drive(*actions):
            w.run(actions)
            if w.errors:
                raise Hold("motion")

        try:
            drive(self.cold())
            with mj.Renderer(w.m, width=320, height=240) as self.renderer:
                drive(*(self.fetch(i) for i in range(3)))
                drive(self.supply())
                drive(self.setup())
                drive(self.load_thermal(), self.return_stock())
                drive(self.cycle())
                drive(self.post())
        except Hold as exc:
            self.status = str(exc)
            w.tick("hold", reason=self.status)
            w.frame()
        result = w.report()
        result.update(
            seed=self.seed,
            order=self.order,
            scene=self.scene,
            status=self.status,
            device=self.device,
            run=self.run_id,
            receipt=self.receipt,
            delay=self.delay,
            tally=self.ledger.report(),
            gel=self.result,
            image_sha=sha256(self.pixels.tobytes()).hexdigest()
            if self.pixels is not None
            else None,
        )
        return result
