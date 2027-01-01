"""Sensor-only digital reference correction and instrument interlocks."""

import json
import math
from .ports import InstrumentPort, digest


class Rejected(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise Rejected(reason)


def numeric(x):
    return type(x) in (float, int) and math.isfinite(x)


def correct(readings, black, white):
    require(
        numeric(black) and numeric(white) and 0.9 <= white - black <= 1.1, "reference"
    )
    require(len(readings) == 8 and all(map(numeric, readings.values())), "zones")
    return {key: (y - black) / (white - black) for key, y in readings.items()}


def inspect(s, port: InstrumentPort, log):
    d = s.state
    item = d["slots"]["reader"]
    require(
        item == s.item
        and d["at"] == "reader"
        and d["support"]
        and not d["grip"]
        and d["braked"]
        and d["locked"]
        and d["locks"]["reader"] == s.order,
        "seat",
    )
    action = s.order + "-read"
    binding = [s.order, item, d["at"]]
    request = dict(
        action=action,
        order=s.order,
        item=item,
        carrier=s.unit,
        device="D01",
        probe=d["probe"],
        lot=s.lot,
        box=d["box"],
        hole=d["hole"],
        calibration=d["calibration"],
    )
    d.update(commands=1, access=False, gate=True)
    log("start", action=action)
    ack = port.call("start", action, request=request)
    if ack is None:
        log("query_start", action=action)
        ack = port.call("lookup", action)
    require(
        isinstance(ack, dict)
        and ack.get("request") == request
        and type(ack.get("run")) is str
        and ack["run"]
        and "/" not in ack["run"],
        "acceptance",
    )
    run = d["run"] = ack["run"]
    got = ack["request"]
    d["registry"] = s.check(
        "DEV01",
        key=action,
        request=binding,
        registry={},
        ack=[got["action"], got["order"], got["item"], d["at"]],
    )["change"]["registry"]
    log("accepted", run=run)
    reply = port.call("complete", action, run=run)
    require(isinstance(reply, dict) and not reply.get("error"), "completion")
    require(
        {
            "raw",
            "action",
            "item",
            "version",
            "state",
            "elapsed",
            "run",
            "temperatures",
            "locked",
            "stopped",
            "access",
        }
        <= reply.keys()
        and isinstance(reply["raw"], str)
        and type(reply["elapsed"]) is int
        and type(reply["version"]) is int
        and isinstance(reply["temperatures"], list)
        and all(
            isinstance(row, list) and len(row) == 2 and all(map(numeric, row))
            for row in reply["temperatures"]
        )
        and all(isinstance(reply[k], list) for k in ("locked", "stopped", "access")),
        "completion_schema",
    )
    raw = reply["raw"]
    stamp = [
        reply["action"],
        reply["item"],
        reply["version"],
        reply["state"],
        digest(raw),
        reply["elapsed"],
    ]
    done = s.check(
        "DEV02",
        key=action,
        item=item,
        version=1,
        events=[stamp] if reply["run"] == run else [],
        deadline=12,
    )["change"]
    d["device_result"] = stamp
    log("done", run=run, sha=done["result"])
    s.tick += reply["elapsed"]
    s.check(
        "DEV04",
        samples=reply["temperatures"],
        setpoint=20,
        start=0,
        finish=9,
        max_step=1,
        band=0.5,
    )
    s.check(
        "DEV05",
        carrier=got["carrier"],
        approved=[s.unit],
        balanced=bool(d["support"]),
        locked=reply["locked"],
        stopped=reply["stopped"],
        access=reply["access"],
    )
    data = json.loads(raw)
    require(
        isinstance(data, dict)
        and {"run", "version", "unit", "readings", "reference"} <= data.keys()
        and all(data.get(k) == v for k, v in request.items())
        and data["run"] == run
        and type(data["version"]) is int
        and data["version"] == 1
        and data["unit"] == "a.u.",
        "raw_identity",
    )
    values = data["readings"]
    require(isinstance(values, dict) and all(map(numeric, values.values())), "zones")
    zones = {str(i): f"{item}-{i}" for i in range(8)}
    spec = ["optical", s.unit, "a.u.", list(zones.values())]
    result = s.check(
        "DEV07",
        binding=spec,
        sample=["optical", data["carrier"], data["unit"], list(values)],
        raw=raw,
        values=values,
    )["change"]
    require(not result["missing"] and result["file"] == done["result"], "raw_file")
    d["lineage"] = s.check(
        "DEV06",
        source=item,
        assigned=zones,
        outputs={str(i): name for i, name in enumerate(values)},
    )["change"]["lineage"]
    ref = data["reference"]
    require(
        isinstance(ref, dict)
        and isinstance(ref.get("device"), str)
        and {"black", "white"} <= ref.keys(),
        "reference",
    )
    black, white = ref["black"], ref["white"]
    require(numeric(black) and numeric(white), "reference")
    for name, value, nominal in (("black", black, 0), ("white", white, 1)):
        s.check(
            "DEV08",
            request=[item, "R01-" + name, "a.u.", run],
            observed=[
                data["item"],
                ref["device"] + "-" + name,
                data["unit"],
                data["run"],
            ],
            time=s.tick,
            now=s.tick + 1,
            value=value,
            span=[-0.1, 1.1],
            drift=value - nominal,
        )
    d["corrected"] = correct(values, black, white)
    d["outbox"] = s.check(
        "LOG02",
        binding=binding,
        completed=[data["order"], data["item"], d["at"]],
        raw=raw,
        version="v1",
    )["change"]["outbox"]


def release(s, port: InstrumentPort, log):
    d = s.state
    action, item, _, _, file, _ = d["device_result"]
    run = d["run"]
    times = s.command("poll", deadline=6, limit=4)["change"]["frames"]
    answers = []
    d["queries"] = []
    for clock in times:
        reply = port.call("permit", action, run=run, clock=clock)
        require(
            isinstance(reply, dict)
            and reply.get("run") == run
            and type(reply.get("clock")) is int
            and reply.get("clock") == clock
            and isinstance(reply.get("item"), str)
            and type(reply.get("clear")) is bool
            and type(reply.get("granted")) is bool,
            "stale_permission",
        )
        d["queries"].append(clock)
        answers.append([reply["item"], reply["granted"], reply["clear"]])
        log(
            "permission",
            run=run,
            clock=clock,
            granted=reply["granted"],
            clear=reply["clear"],
        )
        if reply["granted"] and reply["clear"]:
            break
    d["released"] = s.check(
        "DEV03", item=item, done=file == d["outbox"]["sha"], frames=answers, budget=4
    )["change"]["retrieve"]
    d.update(gate=False, access=True)
