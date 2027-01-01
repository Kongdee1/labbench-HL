"""Run the part models and write results.json next to this file."""

import json
from pathlib import Path

from .spec import Spec
from .seat import Seat
from .septum import Puncture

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
        "septum": {"single": Puncture(spec).push(), "series": Puncture(spec).series()},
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
    print("septum", out["septum"]["single"]["outcome"], out["septum"]["single"]["peak_force_n"], "N")


if __name__ == "__main__":
    main()
