"""Composed digital jobs. Fixture feedback is synthetic, never a hardware adapter."""

import gzip
from collections import Counter
from random import Random
from statistics import mean, median, stdev
from .cases import samples
from .study import HERE, channel, CANDIDATES, encode, sha, percentile, write, read


class Stopped(Exception):
    pass


class Trace:
    def __init__(self, step, seed):
        self.step = step
        self.fixtures = samples(seed)
        self.trace = []
        self.observations = {}

    def __call__(self, code, **changes):
        obs = {**self.fixtures[code].obs, **changes}
        out = self.step(code, obs)
        self.trace.append(dict(id=code, inputs=obs, out=out))
        if "error" in out:
            raise ValueError((code, out))
        if "stop" in out:
            raise Stopped(out["stop"])
        return out


def calibrate(do, rng, drift):
    combo = do("CAL01")["change"]["bound"]
    slope = rng.uniform(4.86, 5.14)
    points = []
    for tick in (20, 60, 100, 40, 80):
        # Virtual calibration station runs to completion before the operational job.
        net = tick * slope * 0.998 + rng.uniform(-0.04, 0.04)
        after = [25 + net - 0.05 + k for k in (-0.01, 0, 0.01, 0)]
        if drift and tick == 60:
            after[-1] += 1
        m = do("CAL02", before=[25] * 4, after=after)
        v = do("CAL03", net_mg=m["value"])
        points.append([tick, v["value"]])
    curve = do("CAL04", points=points[:3], checks=points[3:], combo=combo)["change"][
        "curve"
    ]
    return slope, curve


def volume(do, seed, mode):
    rng = Random(seed + 311)
    g, curve = calibrate(do, rng, mode == "drift")
    target = do("VOL01")
    requested = target["change"]
    dest = requested["route"][1]
    do.observations["target_ul"] = target["value"]
    chosen = do(
        "VOL02",
        curves=[curve],
        combination=curve["combo"],
        amounts=[target["value"]],
        now=101 if mode == "expired" else 10,
    )["change"]
    box = do("TIP01")["change"]
    hole = do("TIP02", box=box["box"], holes=box["holes"], claims={})["change"]
    i = hole["hole"]
    spent = box["holes"][:]
    spent[i] = "spent"
    mounted = do(
        "TIP03",
        hole=i,
        owner=hole["claims"][str(i)],
        prior=box["holes"],
        after=spent,
        scan=box["lot"],
        lot=box["lot"],
    )["change"]
    do("VOL03", amount_ul=target["value"])
    tick = chosen["ticks"][0]
    sensor = rng.uniform(0.28, 0.88)
    load = do(
        "VOL04",
        ticks=tick,
        position=[0, tick / 2, tick],
        mounted=mounted["mounted"] == curve["combo"][0],
        response=[sensor, 1.2 if mode == "block" else sensor, sensor],
    )["change"]
    transit = do(
        "VOL05",
        destination=dest,
        observed=dest,
        signal=[load["signal"], sensor - 0.01],
        drip=mode == "leak",
    )["change"]
    delivery = do(
        "VOL06",
        ticks=load["stroke"],
        curve=chosen["curve"],
        signal=load["signal"],
        receiver=transit["at"],
        scan=dest,
        now=10,
    )["change"]
    disposal = do(
        "TIP04",
        hole=i,
        spent=[i],
        bin_before=2,
        bin_after=2 if mode == "missing-tip" else 3,
    )["change"]
    # This model is isolated from the controller. Command is a virtual dial position.
    residual = (sensor - 0.2) * rng.uniform(3.5, 5.5) + rng.uniform(0.05, 0.35)
    if mode == "retained":
        residual += 5
    if mode == "shift":
        residual *= 2
    debited = delivery["command"] * g
    added = debited - residual
    do.observations.update(
        delta_ul=added, error_ul=added - target["value"], residual_ul=residual
    )
    do(
        "VOL07",
        destination=dest,
        actual="other" if mode == "misroute" else dest,
        initial_ul=25,
        final_ul=25 + added,
        target_ul=target["value"],
        tolerance_ul=requested["tolerance_ul"],
        loss_ul=0,
        residual_ul=residual,
        debited_ul=debited,
        disposed=disposal["empty"],
    )


def order(do, seed, mode):
    obs = do.fixtures["STORE01"].obs
    item = do("STORE01")["change"]["registered"]
    chosen = do("STORE02")["change"]
    slot = chosen["cell"]
    work = do(
        "PLAN01", targets=[[item, "move", "item", 1]], allowed=["move", "return"]
    )["change"]["order"]
    reserved = do("PLAN02", order=work, home=slot)["change"]
    do("PLAN03")
    do("NAV03")
    nav = do.fixtures["NAV01"].obs
    goal = nav["goal"]
    do("NAV05", path=[nav["start"], goal], reach=700, obstacles=[[0, 200, 10]])
    arrived = do("NAV01")["change"]["path"][-1]
    station = do("NAV02", offset=[x - y for x, y in zip(goal, arrived)])["change"][
        "station"
    ]
    do("ID01", scan=station)
    do("ID02", item=chosen["selected"], slot=slot)
    do("ID03")
    do("OPEN01")
    do("OPEN02", force=[1, 14, 1] if mode == "jam" else [1, 3, 1])
    issued = do("STORE03", slot=slot)["change"]["issued"]
    held = do("PICK01", item=issued)["change"]["gripped"]
    do("PICK02", object_z=[0, 2, 8] if mode == "slip" else [0, 5, 10])
    do("PICK03")
    do("PICK04")
    do("PICK05")
    device = do(
        "PICK06",
        item=held,
        spots={slot: "empty", station: held},
        from_slot=slot,
        to_slot=station,
    )["change"]["owner"]
    do("OPEN03")
    do("OPEN04")
    request = [work, item, device]
    key = obs["lot"]
    received = do("DEV01", key=key, request=request, ack=[key, *request], registry={})[
        "change"
    ]
    if mode == "retry":
        duplicate = do(
            "DEV01",
            key=key,
            request=request,
            ack=[key, *request],
            registry=received["registry"],
        )
        assert duplicate["value"] == 0
    completion = do("DEV02", key=received["accepted"], item=item)["change"]
    count = 6 if mode == "slow" else 4
    feedback = [[item, 0, 1] for _ in range(count)]
    if mode != "locked":
        feedback[-1][1] = 1
    returned = do("DEV03", item=item, frames=feedback)["change"]["retrieve"]
    home = do(
        "PICK06",
        item=returned,
        spots={slot: returned, device: "empty"},
        from_slot=device,
        to_slot=slot,
    )["change"]
    back = do(
        "LOG01",
        order=work,
        home=home["owner"],
        item=home["item"],
        locks=reserved["locks"],
    )["change"]
    entry = do("LOG02", binding=request, completed=request, raw=completion["result"])[
        "change"
    ]["outbox"]
    stamp = [work, entry["sha"] if mode != "offline" else "unconfirmed", key]
    confirm = do("LOG03", outbox=entry, ack=stamp, posted={})["change"]
    if mode == "retry":
        duplicate = do("LOG03", outbox=entry, ack=stamp, posted=confirm["posted"])
        assert duplicate["value"] == 0
    do(
        "LOG04",
        order=work,
        required=["home", "result"],
        receipts={"home": back["returned"], "result": confirm["posted"][work][1]},
    )


def mass(do, seed, mode):
    tare = do("MASS01")["change"]["tare"]
    load = do("MASS04")["value"]
    goal = load - 1
    net = do(
        "MASS05",
        load=load,
        goal=goal,
        pulses=[goal - 1, 1],
        net=goal,
        limit=1 if mode == "short" else 3,
    )["value"]
    measured = do("MASS02", series=[tare + net] * 4, tare=tare)["value"]
    do(
        "MASS03",
        net=measured,
        target=goal,
        independent=net,
        reference_bias=0.6 if mode == "bias" else 0.02,
    )


JOBS = {
    "volume": (
        volume,
        {
            "normal": "",
            "drift": "CAL02",
            "expired": "VOL02",
            "block": "VOL04",
            "leak": "VOL05",
            "missing-tip": "TIP04",
            "misroute": "VOL07",
            "retained": "VOL07",
            "shift": None,
        },
    ),
    "order": (
        order,
        {
            "normal": "",
            "retry": "",
            "jam": "OPEN02",
            "slip": "PICK02",
            "locked": "DEV03",
            "offline": "LOG03",
            "slow": None,
        },
    ),
    "mass": (mass, {"normal": "", "short": "MASS05", "bias": "MASS03"}),
}


def execute(step, seed, job, mode):
    do = Trace(step, seed)
    fn, targets = JOBS[job]
    stop, reason = "", ""
    try:
        fn(do, seed, mode)
    except Stopped as ex:
        stop = do.trace[-1]["id"]
        reason = str(ex)
    return dict(
        seed=seed,
        job=job,
        mode=mode,
        stop=stop,
        reason=reason,
        expected=targets[mode],
        **do.observations,
        trace=do.trace,
    )


def summaries(rows):
    report = {}
    for job, (_, groups) in JOBS.items():
        for group, target in groups.items():
            batch = [r for r in rows if r["mode"] == group and r["job"] == job]
            info = dict(
                count=len(batch),
                expected=target,
                completed=sum(not r["stop"] for r in batch),
                stops=dict(Counter(r["stop"] for r in batch if r["stop"])),
            )
            if target is not None:
                info["matched"] = sum(r["stop"] == target for r in batch)
            if job == "volume" and group in ("normal", "shift"):
                values = [r for r in batch if "error_ul" in r]

                def describe(series):
                    errors = [r["error_ul"] for r in series]
                    if not errors:
                        return {"n": 0}
                    return dict(
                        n=len(errors),
                        bias_ul=mean(errors),
                        median_abs_ul=median(map(abs, errors)),
                        p95_abs_ul=percentile(list(map(abs, errors)), 0.95),
                        sd_ul=stdev(errors) if len(errors) > 1 else None,
                        mean_residual_ul=mean(r["residual_ul"] for r in series),
                        accepted=sum(not r["stop"] for r in series),
                    )

                info.update(
                    all=describe(values),
                    by_target={
                        str(v): describe([r for r in values if r["target_ul"] == v])
                        for v in (150, 200, 350, 420)
                    },
                )
            report[job + "/" + group] = info
    return report


def replay(start, name, persist):
    with channel(CANDIDATES[name]) as step:
        rows = [
            execute(step, seed, job, mode)
            for seed in range(start, start + 64)
            for job, (_, modes) in JOBS.items()
            for mode in modes
        ]
    raw = b"".join(encode(row) + b"\n" for row in rows)
    summary = dict(start=start, name=name, sha256=sha(raw), results=summaries(rows))
    base = HERE / "validation"
    data, report = base / f"flows-{name}.jsonl.gz", base / f"flows-{name}.json"
    if persist:
        data.write_bytes(gzip.compress(raw, mtime=0))
        write(report, summary)
    else:
        assert raw == gzip.decompress(data.read_bytes()) and read(report) == summary
    print(name, "flows", len(rows), summary["results"]["volume/normal"]["all"])
