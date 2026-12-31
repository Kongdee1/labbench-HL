"""Cross-check digital receipts and interlocks after the original C1 checks."""

import json

from policies.capabilities_v1.core import Halt, require
from .logistics import bit, identifier, number, unique


def _version(value):
    return (type(value) is int and value > 0) or identifier(value)


def _fields(pairs):
    record = dict(pairs)
    require(len(record) == len(pairs), "duplicate-field")
    return record


def _read(raw):
    # The simulator also supports opaque text results. Only structured
    # records expose a second copy of the item identity or readings.
    if not raw.lstrip().startswith("{"):
        return {}
    try:
        return json.loads(raw, object_pairs_hook=_fields)
    except (ValueError, RecursionError) as exc:
        raise Halt("damaged-record") from exc


def _binding(binding):
    require(
        isinstance(binding, list) and len(binding) == 3 and unique(binding), "binding"
    )


def _file(binding, raw, version):
    _binding(binding)
    require(_version(version), "version")
    saved = _read(raw)
    if "item" in saved:
        require(saved["item"] == binding[1], "wrong-item")


def _device(code, o):
    if code == "DEV01":
        require(identifier(o["key"]), "action")
        _binding(o["request"])
        if o["key"] in o["registry"]:
            _binding(o["registry"][o["key"]])
    elif code == "DEV02":
        require(_version(o["version"]) and number(o["deadline"]), "version")
        for event in o["events"]:
            if event[0] == o["key"]:
                require(
                    len(event) == 6
                    and event[1:3] == [o["item"], o["version"]]
                    and _version(event[2])
                    and (event[3] != "done" or identifier(event[4]))
                    and number(event[-1])
                    and event[-1] >= 0,
                    "conflicting-event",
                )
    elif code == "DEV03":
        # The last measured state is authoritative. An earlier permit
        # cannot override a withdrawn permission or a newly occupied gate.
        require(
            bit(o["done"])
            and type(o["budget"]) is int
            and len(o["frames"]) <= o["budget"],
            "budget",
        )
        for item, released, clear in o["frames"]:
            require(
                item == o["item"] and bit(released) and bit(clear), "release-signal"
            )
        require(released and clear, "permission-revoked")
    elif code == "DEV04":
        require(
            all(
                number(o[k])
                for k in ("start", "finish", "max_step", "band", "setpoint")
            )
            and o["start"] >= 0
            and all(number(t) and number(v) for t, v in o["samples"]),
            "clock",
        )
    elif code == "DEV05":
        require(
            isinstance(o["approved"], list)
            and unique(o["approved"])
            and bit(o["balanced"])
            and all(bit(v) for k in ("locked", "stopped", "access") for v in o[k]),
            "interlock",
        )
    elif code == "DEV06":
        outputs = o["outputs"]
        require(
            identifier(o["source"])
            and unique(outputs.values())
            and all(identifier(k) and k != v for k, v in outputs.items()),
            "output-id",
        )
    elif code == "DEV07":
        wells = o["binding"][-1]
        require(isinstance(wells, list) and unique(wells), "well-map")
        require(
            all(number(v) or v == "missing" for v in o["values"].values()),
            "invalid-reading",
        )
        raw = _read(o["raw"])
        if o["raw"].lstrip().startswith("{"):
            readings = raw.get("readings")
            require(
                readings == o["values"]
                and all(number(v) or v == "missing" for v in readings.values()),
                "file-mismatch",
            )
    elif code == "DEV08":
        require(
            isinstance(o["request"], list)
            and all(map(identifier, o["request"][:3]))
            and _version(o["request"][-1])
            and all(number(o[k]) for k in ("time", "now", "value", "drift"))
            and o["time"] >= 0
            and len(o["span"]) == 2
            and all(map(number, o["span"]))
            and o["span"][0] < o["span"][1],
            "sensor",
        )


def _log(code, o):
    if code == "LOG01":
        require(
            all(identifier(o[k]) for k in ("order", "item", "home"))
            and bit(o["supported"])
            and bit(o["withdrawn"]),
            "return",
        )
    elif code == "LOG02":
        _file(o["binding"], o["raw"], o["version"])
    elif code == "LOG03":
        record = o["outbox"]
        require(set(record) == {"binding", "raw", "sha", "version"}, "outbox")
        _file(record["binding"], record["raw"], record["version"])
        key, _, receipt = o["ack"]
        # A repeated receipt for the same key remains idempotent.
        require(
            identifier(receipt)
            and all(
                len(stamp) == 2 and (other == key or stamp[1] != receipt)
                for other, stamp in o["posted"].items()
            ),
            "receipt-reuse",
        )
    elif code == "LOG04":
        require(
            identifier(o["order"])
            and unique(o["closed"])
            and isinstance(o["pending"], list)
            and unique(o["receipts"].values()),
            "closure",
        )


def _recovery(code, o):
    if code == "ERR01":
        require(
            unique(o["affected"])
            and all(identifier(o["owners"][key]) for key in o["affected"]),
            "ownership",
        )
        previous = -1
        for tick, trusted in o["history"]:
            require(
                number(tick) and tick >= 0 and tick > previous and bit(trusted),
                "clock",
            )
            previous = tick
    elif code == "ERR02":
        state = o["observed"]
        require(
            bit(o["frozen"])
            and number(o["epoch"])
            and number(o["seen"])
            and o["epoch"] >= 0
            and all(identifier(state[k]) for k in ("station", "item", "occupancy"))
            and bit(state["lock"])
            and bit(state["support"]),
            "unresolved",
        )
    elif code == "ERR03":
        for event in o["events"]:
            if event[0] == o["key"]:
                require(
                    len(event) == 3 and event[1] == o["item"] and identifier(event[2]),
                    "action-conflict",
                )
    elif code == "ERR04":
        inventory = o["inventory"]
        # A duplicate item on the other side of an isolation boundary makes
        # the quarantine set ambiguous. Keep the station on hold.
        require(
            set(o["adjacency"]) == set(inventory)
            and all(
                isinstance(neighbors, list) and set(neighbors) <= inventory.keys()
                for neighbors in o["adjacency"].values()
            )
            and all(isinstance(items, list) for items in inventory.values())
            and unique([item for items in inventory.values() for item in items]),
            "hold-all",
        )
    elif code == "ERR05":
        # Inspect even the samples *after* the first detected fault before
        # trusting a proposed localization of the blockage.
        require(number(o["limit"]), "force-limit")
        for part, force, advance, supported in o["samples"]:
            require(
                identifier(part)
                and number(force)
                and number(advance)
                and bit(supported)
                and supported,
                "manual-hold",
            )
    elif code == "ERR06":
        require(
            o["states"]
            and bit(o["approved"])
            and bit(o["reconciled"])
            and number(o["now"])
            and number(o["expires"])
            and o["now"] >= 0,
            "no-resume",
        )


def guard(code, obs):
    {"DEV": _device, "LOG": _log, "ERR": _recovery}[code[:-2]](code, obs)
