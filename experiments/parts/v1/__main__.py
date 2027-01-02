"""Run the part models and write results.json next to this file."""

import json
from pathlib import Path

from .spec import Spec
from .seat import Seat
from .septum import Puncture, aim
from .holder import Holder
from .cup import Pan
from .boundary import with_faults
from .place import Place

HERE = Path(__file__).resolve().parent


def main():
    spec = Spec()
    seat = Seat(spec, lift=0.5, shift=0.3, yaw=0.3)
    out = {
        "seat": {
            "repeatability": seat.repeatability(),
            "capture": seat.capture(),
            "dither": [seat.dither(off, force_n=0.6) for off in (-0.2, -0.4, -0.8)],
        },
        "septum": {"single": Puncture(spec).push(), "series": Puncture(spec).series(), "aim": aim(spec)},
        "cup": Pan(spec).compare(),
        "boundary": with_faults(spec),
        "place": {
            "carried_height_mm": Place(spec).carried_height_mm((0.5, 0.0)),
            "cradle": Place(spec).cradle(),
            "orderings": {f"{off[0]}mm": Place(spec).compare(off) for off in ((0.2, 0.0), (1.0, 0.0))},
        },
        "holder": {
            "needed": Holder(spec).needed(),
            "without_retention": Holder(spec, retention_n=0.0).withdraw(drag_n=2.0),
            "with_retention": Holder(spec, retention_n=3.0).withdraw(drag_n=2.0),
        },
    }
    out["inputs"] = spec.provenance()
    out["caveat"] = (
        "全部结果出自仿真，且多数输入仍是假设值，只能用来排除方案和定出要求，不能当实测。"
        "每项结果依赖的参数见 inputs。"
    )
    (HERE / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(out["inputs"], ensure_ascii=False, indent=1))
    print("seated", out["seat"]["repeatability"]["seated"], out["seat"]["repeatability"]["spread_mm"])
    print("capture", out["seat"]["capture"]["capture_mm"], "mm")
    print("aim tolerance", out["septum"]["aim"]["aim_tolerance_mm"], "mm")
    print("septum", out["septum"]["single"]["outcome"], out["septum"]["single"]["peak_force_n"], "N")
    print("cup reads", out["cup"]["collar_clear"]["reading_g"], "g, error",
          out["cup"]["collar_clear"]["error_mg"], "mg")
    print("carried to", out["place"]["carried_height_mm"], "mm before lowering")
    print("cradle", out["place"]["cradle"])
    print("place 1.0mm", {k: v["seated"] for k, v in out["place"]["orderings"]["1.0mm"].items()})
    print("boundary", {k: v["violations"] for k, v in out["boundary"].items()})
    print("holder needs", out["holder"]["needed"]["required_n"], "N against a",
          out["holder"]["needed"]["weight_n"], "N tube")


if __name__ == "__main__":
    main()
