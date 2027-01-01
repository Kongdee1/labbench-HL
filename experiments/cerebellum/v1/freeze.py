"""冻结：记录被验证的文件哈希、解释器和依赖。验证前运行，验证时复核。"""

import hashlib
import json
import platform
import sys
from pathlib import Path

from .library_params import gaps, rests_on

ROOT = Path(__file__).resolve().parents[3]
FILES = (
    "policies/cerebellum_v1/learned.py",
    "policies/cerebellum_v1/fixed.py",
    "experiments/cerebellum/v1/plants.py",
    "experiments/cerebellum/v1/params.json",
    "experiments/cerebellum/v1/run.py",
    "experiments/cerebellum/v1/order.py",
    "experiments/cerebellum/v1/library_params.py",
    "library/parts/lab-v1-sim.json",
)


def digests():
    return {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in FILES}


def record():
    return {
        "files": digests(),
        "rests_on": rests_on(),
        "library_gaps": gaps(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "note": "装置参数由 library/parts/lab-v1-sim.json 换算；该文件一并按哈希锁定。库里 36 项仍为假设值。",
    }


def check(path):
    saved = json.loads(Path(path).read_text())["files"]
    now = digests()
    bad = [f for f in saved if saved[f] != now.get(f)]
    if bad:
        raise SystemExit(f"Changed after freeze: {bad[0]}")
    return True


if __name__ == "__main__":
    out = Path(__file__).parent / "freeze.json"
    out.write_text(json.dumps(record(), indent=2, ensure_ascii=False) + "\n")
    print(out)
