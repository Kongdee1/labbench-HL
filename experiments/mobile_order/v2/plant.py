"""Continuous MuJoCo motion. Actuator targets only. No writes to generalized positions."""

from hashlib import sha256
from math import ceil
from random import Random
import mujoco as mj
import numpy as np

from .scene import xml, decode, SITES, DT, Y, HEAD, TIPS, BIN


class Stop(Exception):
    pass


def guard(test, reason):
    if not test:
        raise Stop(reason)


class Mobile:
    def __init__(self, seed, mode, record=False):
        self.seed = seed
        self.mode = mode
        r = Random(seed)
        self.item = f"B{r.getrandbits(32):08x}"
        delta = [r.uniform(-0.002, 0.002) for _ in SITES]
        if mode == "shift":
            delta[-1] = r.uniform(0.006, 0.010)
        self.xml = xml(self.item, delta, r.uniform(-0.002, 0.002), mode)
        self.m = mj.MjModel.from_xml_string(self.xml)
        self.d = mj.MjData(self.m)
        self.d.ctrl[:] = [0, 0, -0.32, 0, 0, 1.045, 0.052, 0.052]
        self.r = mj.Renderer(self.m, width=320, height=240)
        self.names = [self.m.geom(i).name for i in range(self.m.ngeom)]
        self.record = record
        self.frames = []
        self.snaps = []
        self.images = []
        self.moves = []
        self.volumes = []
        self.gripped = None
        self.trace = []
        self.holes = ["fresh", "absent" if mode == "missing_tip" else "fresh"]
        self.bin = ["previous"] * 2 if mode == "full" else []
        self.holder = "S101"
        self.site = None
        self.locked = False
        self.pending = None
        self.min_force = 1e6
        self.advance(100)

    def close(self):
        self.r.close()

    def log(self, kind, **fields):
        self.trace.append(dict(t=round(self.d.time, 3), event=kind, **fields))

    def touches(self, a, b):
        return tuple(sorted((a, b))) in self.contacts

    def advance(self, n=5):
        mj.mj_step(self.m, self.d, nstep=n)
        self.contacts = set()
        force = [0.0, 0.0]
        for index, c in enumerate(self.d.contact):
            a, b = self.names[c.geom1], self.names[c.geom2]
            self.contacts.add(tuple(sorted((a, b))))
            for k, pad in enumerate(("left", "right")):
                if pad in (a, b):
                    obj = b if pad == a else a
                    guard(obj in ("sample", "head0", "head1"), "finger_obstacle")
                    if self.gripped:
                        guard(obj == self.gripped, "cross_grip")
                    f = np.empty(6)
                    mj.mj_contactForce(self.m, self.d, index, f)
                    force[k] += float(f[0])
            guard("floor" not in (a, b), "drop")
            guard(
                not (
                    {a, b} & {"chassis", "deck", "mast", "nest"}
                    and {a, b} - {"sample", "nest", "chassis", "deck", "mast"}
                ),
                "base_contact",
            )
        self.force = force
        if self.gripped:
            guard(min(force) > 0.01, "lost_grip")
            self.min_force = min(self.min_force, min(force))
        if self.record and (
            not self.frames or self.d.time - self.frames[-1][0] >= 0.0399
        ):
            self.frames.append((round(self.d.time, 3), self.d.qpos.copy()))

    def move(self, **targets):
        begin = self.d.ctrl.copy()
        end = begin.copy()
        ids = {"drift": 0, "x": 1, "y": 2, "a": 3, "b": 4, "z": 5, "gap": 6}
        for name, v in targets.items():
            end[ids[name]] = v
            if name == "gap":
                end[7] = v
        guard(
            (end >= self.m.actuator_ctrlrange[:, 0]).all()
            and (end <= self.m.actuator_ctrlrange[:, 1]).all(),
            "limit",
        )
        delta = np.abs(end - begin)
        speeds = np.array([0.04, 1.0, 0.52, 0.6, 0.65, 0.34, 0.15, 0.15])
        # Smooth fifth-order reference with bounded speed and acceleration.
        frames = ceil(
            max(0.08, max(delta / speeds) * 1.88, max(np.sqrt(5.78 * delta / 2.5)))
            / (5 * DT)
        )
        frames *= 5
        for j in range(1, frames + 1):
            u = j / frames
            self.d.ctrl[:] = begin + (end - begin) * u**3 * (10 - 15 * u + 6 * u * u)
            if j % 5:
                mj.mj_step(self.m, self.d)
            else:
                self.advance(1)
        for _ in range(16):
            self.advance()
        for k in range(6):
            if delta[k]:
                axis = ("drift", "drive", "base", "a", "b", "lift")[k]
                guard(
                    abs(self.d.joint(axis).qpos[0] - end[k]) < 0.0006, "following_error"
                )

    def photo(self, kind, read=True):
        self.r.update_scene(self.d, camera="wristcam")
        rgb = self.r.render().copy()
        hit = decode(rgb[40:200, 80:240]) if read else None
        self.snaps.append(
            dict(
                t=round(self.d.time, 3),
                kind=kind,
                read=hit,
                sha=sha256(rgb.tobytes()).hexdigest(),
            )
        )
        if self.record:
            self.images.append(rgb)
        return hit, rgb

    def station(self):
        if not np.allclose(self.d.ctrl[[3, 4, 5]], [0.133, Y, 1.015]):
            self.move(a=0.133, b=Y, z=1.015)
        hit, _ = self.photo("station")
        guard(hit is not None, "unreadable_station")
        return hit

    def nav(self, code, arg):
        if code == "NAV01":
            guard(not self.locked and self.gripped is None, "driving")
            self.site = arg
            self.move(x=SITES[arg])
            self.move(y=0)
            _, dx, _ = self.station()
            return dict(dx=dx * 1000)
        if code == "NAV02":
            guard(abs(arg) <= 12, "correction")
            self.move(x=self.d.ctrl[1] + arg / 1000)
            _, dx, _ = self.station()
            self.locked = abs(dx) <= 0.0006
            self.log("dock", site=self.site, dx_mm=dx * 1000, locked=self.locked)
            return dict(dx=dx * 1000, locked=self.locked)
        if code == "NAV03":
            guard(
                self.holder == "nest"
                and self.touches("sample", "nest")
                and self.gripped is None,
                "stow",
            )
            self.move(a=0, b=0, z=1.045)
        if code == "NAV04":
            guard(
                self.locked and self.holder == "nest" and abs(self.d.ctrl[4]) < 0.001,
                "departure",
            )
            self.locked = False
            self.move(y=-0.32)
        return True

    def identify(self, code):
        guard(self.locked, "unlocked")
        if code == "ID01":
            label, dx, _ = self.station()
            return label if abs(dx) <= 0.0006 else None
        y = 0 if self.holder == "nest" else Y
        if code == "ID02":
            self.move(a=0, b=y, z=1.015)
            hit, _ = self.photo("sample")
            self.pending = None
            if hit and hit[0] == self.item:
                self.pending = [hit[1], y + hit[2], Y - y]
            return hit[0] if hit else None
        guard(self.pending is not None, "no_code")
        self.move(a=0, b=Y - y, z=1.015)
        _, rgb = self.photo("empty", False)
        small = rgb[110:130, 150:170].astype(float)
        return bool(
            ((small[:, :, 2] - small[:, :, 0] > 60) & (small[:, :, 1] > 80)).mean()
            > 0.9
        )

    def grip(self, obj, a, b, z):
        self.move(a=a, b=b, z=1.045)
        self.move(z=z)
        self.move(gap=0.0238)
        guard(
            all(self.touches(obj, p) for p in ("left", "right"))
            and min(self.force) > 0.1,
            "no_grip",
        )
        self.gripped = obj
        self.log("grip", object=obj, force=self.force)

    def open(self):
        self.gripped = None
        self.move(gap=0.052)
        self.move(z=1.045)

    def pick(self, code):
        guard(self.locked and self.pending is not None, "pickup_permit")
        x, y, dest = self.pending
        if code == "PICK01":
            self.grip("sample", x, y, 0.857)
        elif code == "PICK02":
            self.move(z=1.045)
            guard(self.d.body("sample").xpos[2] > 1.0, "lift")
        elif code == "PICK03":
            self.move(a=0, b=dest)
        elif code == "PICK04":
            self.move(z=0.859)
            self.move(z=0.85697)
            self.seat = "nest" if dest == 0 else "pad" + self.site
            guard(self.touches("sample", self.seat), "not_supported")
        elif code == "PICK05":
            self.open()
        elif code == "PICK06":
            obj = self.d.body("sample")
            goal = self.d.geom(self.seat).xpos.copy()
            if dest:
                goal[0] -= 0.055
            error = float(np.linalg.norm(obj.xpos[:2] - goal[:2]) * 1000)
            guard(
                self.touches("sample", self.seat)
                and error < 4
                and obj.xmat[-1] > 0.998
                and np.linalg.norm(obj.cvel) < 0.01
                and not any(self.touches("sample", p) for p in ("left", "right")),
                "unstable",
            )
            self.holder = "nest" if dest == 0 else self.site
            self.moves.append(dict(t=round(self.d.time, 3), to=self.holder, mm=error))
            self.pending = None
        return True

    def tools(self, transfer):
        for i, x in enumerate(HEAD):
            guard(len(self.bin) < 2, "waste_full")
            guard(self.holes[i] == "fresh", "out_of_stock")
            head, nose, tip = f"head{i}", f"nose{i}", f"tip{i}"
            self.grip(head, x, Y, 0.878)
            self.move(z=1.045)
            self.move(a=TIPS[i])
            self.move(z=0.8676)
            guard(self.touches(nose, tip), "tip_not_seated")
            eq = self.m.equality(f"socket{i}").id
            self.d.eq_active[eq] = 1
            self.holes[i] = "mounted"
            self.log("mount", head=i, hole=i)
            self.move(z=1.045)
            self.move(a=0)
            guard(self.d.body(tip).xpos[2] > 0.91, "tip_lost")
            self.move(z=1.011)
            row = transfer(i)
            self.volumes.append(row)
            self.log("volume", head=i, ul=row["target"], error=row["error_ul"])
            guard(row["ok"] and row["scale_off"], "volume")
            self.move(z=1.045)
            self.move(a=BIN[i])
            self.move(z=0.897)
            self.d.eq_active[eq] = 0
            self.move(z=1.045)
            guard(self.touches(tip, f"waste{i}"), "eject_failed")
            self.holes[i] = "spent"
            self.bin.append(tip)
            self.log("eject", tip=tip)
            self.move(a=x)
            self.move(z=0.87796)
            self.open()
            guard(self.touches(nose, f"rack{i}"), "head_return")
            self.log("park", head=i)
