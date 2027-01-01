"""Fleet, paired orders and coupled box exchange. No reference results in the inputs."""

from contextlib import closing
from random import Random
import sqlite3
import mujoco as mj
from ...device_handoff.v1.instruments import Rack
from ..v2.scene import decode
from ..v3.fleet import plan
from ..v3.traffic import MAX_HOLD
from .device import LATENCY, batch, prepare, serve
from .model import Y
from .world import World, demand

CASES = (
    "normal",
    "restart",
    "evac",
    "combined",
    "no_reset",
    "no_clear",
    "wrong_box",
    "lost_ack",
)
EVAC = ("evac", "combined", "no_reset", "no_clear")
LAYOUT = (("pad0", True), ("nest1", True), ("nest2", False), ("side1", False))


def exercise(w, i, rack, action, seed):
    # MO3 traffic has no digital order. Use a dry dummy capture with the D01 twin.
    request = dict(action=action, item=f"empty-{i}", device="D01")
    rack.call("fixture", action, noise=seed, volume=0, mass=0, field=[1] * 8, fault="")
    w.tick("start", i, order=action, slot="A", load=i)
    yield from w.wait(LATENCY["start"])
    run = rack.call("start", action, request=request)["run"]
    yield from w.wait(LATENCY["complete"])
    reply = rack.call("complete", action, run=run)
    demand(
        reply["run"] == run
        and reply["item"] == request["item"]
        and reply["state"] == "done",
        "capture",
    )
    for tick in range(1, 7):
        yield from w.wait(LATENCY["permit"])
        gate = rack.call("permit", action, run=run, clock=tick)
        if (
            gate["granted"]
            and gate["clear"]
            and gate["item"] == request["item"]
            and gate["run"] == run
        ):
            w.tick("released", i, order=action, slot="A", load=i)
            return
    demand(False, "locked")


def traffic(seed, scene, record=False):
    plans, ready = plan(seed, scene)
    w = World([(f"nest{i}", False) for i in range(3)], record)

    def signal(i):
        if w.blocker is not None or scene not in ("pause", "blocked"):
            return
        w.blocker = i
        w.tick("pause", i)
        yield from w.wait(MAX_HOLD if scene == "blocked" else 600)
        w.hold = scene == "blocked"
        w.tick("hold" if w.hold else "resume", i)

    def route(i):
        yield from w.wait(ready[i])
        for leg, site in enumerate(plans[i]):
            if w.hold:
                return
            yield from w.drive(i, site, signal=signal)
            if w.hold:
                return
            if site >= 0:
                action = f"T{seed}-{i}-{leg}"
                if site == 2:
                    demand("pad2" not in w.seats, "occupied")
                    w.tick("grant", i, slot="A", order=action, load=i)
                yield from w.transfer(i, i, f"pad{site}")
                if site == 2:
                    yield from exercise(w, i, rack, action, seed)
                yield from w.transfer(i, i, f"nest{i}")
                if site == 2:
                    w.tick("returned", i, order=action, slot="A", load=i)
            if leg + 1 < len(plans[i]):
                yield from w.wait(250)

    with closing(sqlite3.connect(":memory:")) as db:
        rack = Rack(db)
        w.run([route(i) for i in range(3)])
    result = w.report()
    result.update(seed=seed, scene=scene, plans=plans, ready=ready, stopped=w.hold)
    return w, result


def inspect_box(w, renderer, i, k):
    """The controller receives the decoded wrist image only, including at the second handoff."""
    renderer.update_scene(w.d, camera=f"wristcam{i}")
    image = renderer.render()
    hit = decode(image[40:200, 80:240])
    if w.record:
        w.photos.append((w.t, image.copy()))
    w.tick("scan", i, load=k, code=hit[0] if hit else "")
    return hit[0] if hit else ""


def exchange(w, renderer, queue, case, seed):
    demand(case in CASES and len(queue) == 2, "coupled_profile")
    rng = Random(seed)
    ready = [rng.randrange(31) for _ in range(3)]
    first, next_order = queue
    claim = next_order.mobile.order + "-kit"
    manifest = "B00000009" if case == "wrong_box" else "B00000001"
    gate = {"open": False, "stop": False}

    def note(event, i, **kw):
        w.tick(event, i, order=claim, load=0, **kw)

    def inhibit(i, reason):
        gate["stop"] = True
        note("inhibit", i, reason=reason)

    def deliver():
        yield from w.wait(ready[0])
        yield from w.drive(0, 0)
        yield from w.motion(0, y=Y)
        uid = inspect_box(w, renderer, 0, 0)
        demand(uid == "B00000001", "dispatch_uid")
        yield from w.transfer(0, 0, "nest0")
        yield from w.drive(0, 1)
        demand(w.seats[1] == "spent" and w.support[1] <= w.contacts, "old_box")
        yield from w.transfer(0, 0, "pad1")
        note("offered", 0, code=uid)
        if case in EVAC:
            note("fault", 0)
            position = w.encoder[0].copy()
            yield from w.wait(500)
            demand(
                w.stowed(0)
                and max(abs(position - w.encoder[0])) < 0.0006
                and w.seats[0] == "pad1"
                and w.support[0] <= w.contacts
                and not any(x in ("nest0", "side0") for x in w.seats),
                "evac_interlock",
            )
            if case == "no_reset":
                inhibit(0, "no_reset")
                return
            note("reset", 0)
        yield from w.drive(0, -1, slow=case in EVAC)
        if case in EVAC:
            note("retired", 0)
        yield from w.wait(125)
        if case == "no_clear":
            inhibit(0, "no_clear")
            return
        demand(
            w.docks[0] == -1 and w.stowed(0) and w.support[0] <= w.contacts, "clearance"
        )
        note("clear", 0)
        gate.update(open=True, offer=(claim, uid, "pad1"))

    def receive():
        yield from w.wait(ready[1])
        yield from w.drive(1, 1)
        demand(inspect_box(w, renderer, 1, 1) == "B00000002", "old_uid")
        yield from w.transfer(1, 1, "spent")
        yield from w.drive(1, -1)
        note("waiting", 1)
        while not gate["open"] and not gate["stop"]:
            yield True
        if not gate["stop"]:
            note("takeover", 1)
            yield from w.drive(1, 1)
            yield from w.motion(1, y=Y)
            uid = inspect_box(w, renderer, 1, 0)
            if uid != manifest or gate["offer"] != (claim, uid, "pad1"):
                inhibit(1, "wrong_box")
            elif case == "lost_ack":
                yield from w.wait(500)
                inhibit(1, "lost_ack")
            else:
                demand(w.seats[0] == "pad1" and w.support[0] <= w.contacts, "handoff")
                note("accepted", 1, code=uid)
                yield from w.transfer(1, 0, "nest1")
                note("received", 1, code=uid)
                yield from w.drive(1, -1)
        if gate["stop"]:
            demand(next_order.advance("block") == "end", "unsafe_resume")
            w.tick("blocked", 1, order=next_order.mobile.order, load=3, slot="")
            return
        while not first.done:
            yield True
        yield from serve(w, next_order, 1, 3)

    def read():
        yield from w.wait(ready[2])
        yield from serve(w, first, 2, 2)

    w.run([deliver(), receive(), read()])
    return ready


def simulate(step, settings, scene, seed=None, record=False):
    from .judge import outcomes

    coupled = seed is not None
    challenge = {"restart": "after_start", "combined": "blackout"}.get(scene, "clean")
    with prepare(step, settings, "clean" if coupled else scene, challenge) as (
        jobs,
        queue,
    ):
        if coupled:
            w = World(LAYOUT, record)
            w.photos = []
            with mj.Renderer(w.m, width=320, height=240) as renderer:
                ready = exchange(w, renderer, queue, scene, seed)
        else:
            w = World(
                [(p, False) for p in ("nest0", "nest1", "nest2", "pad1")[: len(queue)]],
                record,
            )
            ready = [j.ready for j in queue]
            w.run([batch(w, queue)])
        result = w.report()
        result.update(
            scene=scene, seed=seed, ready=ready, queue=[j.mobile.order for j in queue]
        )
        outcomes(result, jobs)
    return w, result
