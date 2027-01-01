"""python -m skills 跑一张 QP1 示例工单；--catalog 打印大脑看到的技能表。"""

import argparse
import json
import sys

from . import Bench, Order, catalog, default_plan, run_order


def main(argv=None):
    parser = argparse.ArgumentParser(description="QP1 闭管 qPCR 技能层演示")
    parser.add_argument("--catalog", action="store_true", help="只打印技能说明")
    parser.add_argument("--plan", action="store_true", help="只打印默认计划")
    parser.add_argument("--fault", action="append", default=[], help="注入故障，可多次")
    parser.add_argument("--samples", type=int, default=3)
    args = parser.parse_args(argv)

    if args.catalog:
        print(json.dumps(catalog(), ensure_ascii=False, indent=2))
        return 0

    order = Order(
        order="QP1-0001",
        target="gapdh",
        samples=tuple(f"s{i + 1}" for i in range(args.samples)),
    )
    if args.plan:
        print(json.dumps(default_plan(order), ensure_ascii=False, indent=2))
        return 0

    run = run_order(order, Bench(order, args.fault))
    print(json.dumps(run.summary(), ensure_ascii=False, indent=2))
    for result in run.results:
        if not result.ok:
            print(json.dumps(result.as_dict(), ensure_ascii=False, indent=2))
    return 0 if run.ok else 1


if __name__ == "__main__":
    sys.exit(main())
