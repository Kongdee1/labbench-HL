"""Nominal rack CAD and discrete rim sweep. World Y = -v6 radial coordinate."""

from hashlib import sha256
from itertools import combinations
import json
from math import radians
import cadquery as cq

from ..v4.assembly import box, cylinder, tube, cone, axle
from ..v5.assembly import blade
from ..v6.contact import TOP, BOTTOM, H
from .model import HERE, Leaf, RIM, WIDTH, THICK, SPAN, SLOT, BEAD


def components():
    x, y, z = Leaf().xyz
    root = z - SPAN

    def strip(bottom, high):
        return box(x + THICK / 2, y, (bottom + high) / 2, THICK, WIDTH, high - bottom)

    # One solid, with a hemispherical boss on the inside. Slot represents
    # the fixed root; retention details and production tolerances are pending.
    cap = cq.Solid.makeSphere(BEAD, (x, y, z), (-1, 0, 0), 0, 90)
    tab = strip(root - SLOT, z + 2.5).fuse(cap).clean()
    base = box(0, 3, root - 11, 30, 32, 22, 2).cut(cylinder(5.55, -38.9, 24))
    base = base.cut(strip(root - SLOT, root + 1))
    shell = cylinder(RIM, -1, 2)
    ear = (
        cq.Workplane("YZ", origin=(-2.5, 0, 0))
        .polyline([(-u, h) for u, h in TOP + BOTTOM[-2::-1] + [(6.17, 1)]])
        .close()
        .extrude(5)
        .val()
    )
    # Round the PP bridge end about its existing flex line. No rack pin.
    bridge = box(0, (H + 5.5) / 2, 0, 3.2, H - 5.5, 1.05)
    lid = shell.fuse(ear, bridge, axle(0.525, -1.6, 3.2, H, 0)).clean()
    # Tube envelope with explicit rim; the locking lip and compliant seal
    # are represented by the moment threshold in the dynamics, not in CAD.
    barrel = (
        tube(5.4, 4.35, -20, 19)
        .fuse(tube(6.98, 4.35, -2, 1), cone(1.5, 5.4, -38.9, 18.9))
        .clean()
    )
    lid = lid.cut(barrel).clean()
    web = (
        box(0, 8.0, -1.65, 2.5, 3.6, 0.6)
        .fuse(box(0, H, -0.9625, 2.5, 0.48, 0.875))
        .cut(barrel)
        .clean()
    )
    return dict(
        rack=(base, "26455c"),
        vessel=(barrel, "c8d7df"),
        web=(web, "7390a0"),
        lid=(lid, "3769b0"),
        leaf=(tab, "159987"),
        tool=(blade(), "ef9231"),
    )


def sweep(parts):
    spring = Leaf()
    x, y, z = spring.xyz
    fixed = parts["leaf"][0]
    assert len(fixed.Solids()) == 1
    assert fixed.intersect(parts["rack"][0]).Volume() < 1.0e-6
    # Validate sphere position against the actual CAD lid, independently
    # of the contact solver. The strip stays outboard of the lid.
    boss = cq.Solid.makeSphere(BEAD, (x, y, z), (-1, 0, 0), 0, 90)
    for i, j in combinations([n for n in parts if n != "tool"], 2):
        assert parts[i][0].intersect(parts[j][0]).Volume() < 1.0e-5, (i, j)
    samples = []
    for i in range(131):
        lid = parts["lid"][0].rotate((0, H, 0), (1, H, 0), -i)
        dx = spring.deflection(radians(i))
        offset = boss.translate((dx, 0, 0))
        vol = offset.intersect(lid).Volume()
        gap = offset.distance(lid)
        assert vol < 1.0e-5, (i, dx, gap, vol)

        # Check signed gap from sphere centre independently of face trimming.
        def signed(delta):
            return cq.Vertex.makeVertex(x + dx + delta, y, z).distance(lid) - BEAD

        if dx > 0:
            assert abs(signed(0)) < 1.0e-6 and signed(-0.002) < 0 < signed(0.002), i
        else:
            assert signed(0) >= -1.0e-6
        samples.append((i, dx, vol, gap))
    return dict(
        angles=len(samples),
        max_tangent_reading_mm=max(g for i, d, v, g in samples if d > 0),
        touch=[i for i, d, v, g in samples if d > 0],
        peak_mm=max(d for i, d, v, g in samples),
        overlap_mm3=max(v for i, d, v, g in samples),
        liner_bound_mm=x - BEAD - 5.7,
    )


def publish():
    parts = components()
    report = sweep(parts)
    assembly = cq.Assembly(name="EP_rack")
    for name, (s, color) in parts.items():
        assert s.isValid() and len(s.Solids()) == 1, name
        if name == "tool":
            continue
        assembly.add(
            s,
            name=name,
            color=cq.Color(*(int(color[j : j + 2], 16) / 255 for j in (0, 2, 4))),
        )
    assembly.export(str(HERE / "rack.step"))
    cq.exporters.export(parts["leaf"][0], str(HERE / "leaf.step"))
    report["hashes"] = {}
    for name, n in [("leaf.step", 1), ("rack.step", 5)]:
        f = HERE / name
        solids = cq.importers.importStep(str(f)).solids().vals()
        assert len(solids) == n and all(s.isValid() for s in solids)
        report["hashes"][name] = sha256(f.read_bytes()).hexdigest()
    for name in ("assembly.py", "model.py", "../v5/assembly.py", "../v4/assembly.py"):
        report["hashes"][name] = sha256((HERE / name).read_bytes()).hexdigest()
    report["cadquery"] = cq.__version__
    (HERE / "cad.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    publish()
