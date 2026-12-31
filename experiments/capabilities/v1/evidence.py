"""Link earlier simulation evidence to C1 without reclassifying the unit trials."""

import csv
import io
from math import hypot
from statistics import median
from .study import HERE, read, catalog, encode, sha


def evidence():
    legacy = read(HERE / "legacy.json")
    report = read(HERE / "contact/report.json")
    contact = read(HERE / "contact/trials.json")
    assert report["sha256"] == sha(encode(contact))
    rejects = {
        r["seed"]: r["readings"]
        for r in contact
        if r["version"] == "c7" and r["reason"] == "unregistered"
    }
    radial = [hypot(*(median(axis) for axis in zip(*p))) for p in rejects.values()]
    assert all(v > 2 for v in radial)
    original = report["markers"]["outcomes"]["ok"]
    current = report["c7"]["outcomes"]["ok"]
    d = legacy["device"]
    cap = d["normal"]["cap"]
    car, block, gust = legacy["cars"]
    bottle, stop = legacy["island"]
    rack = legacy["rack"]
    dock = legacy["dock"]
    pairs = []

    def add(ids, origin, label, detail, decision, source="legacy.json"):
        for code in ids.split():
            pairs.append(
                dict(
                    id=code,
                    origin=origin,
                    status=label,
                    detail=detail,
                    decision=decision,
                    source=source,
                )
            )

    add(
        "PLAN03",
        "P2",
        "原模型复跑",
        "常规装配放行，制动丢失和双驱偏移各拒绝 1 次。",
        "沿用 P2 装配核对。",
    )
    assert [
        legacy["assembly"][k]["accepted"] for k in ("nominal", "brake", "skew")
    ] == [True, False, False]
    assert all(r["ok"] for r in rack.values())
    wrist = max(leg["peak_N"] for row in rack.values() for leg in row["legs"])
    add(
        "PICK01 PICK02 PICK03 PICK04 PICK05 PICK06",
        "P0",
        "原模型复跑",
        f"{len(rack)} 种空载具各往返一次，12 程均通过，最大腕部轴向力 {wrist:.4f} N。",
        "腕部轴向力与单指接触力不可互换。",
    )
    add(
        "DOCK01",
        "P0 × C1",
        "适用范围冲突",
        f"8 个起点、6 种载具。P0 完成 {original}/48，C1 完成 {current}/48。两个起点的合成偏移为 {radial[0]:.3f} 和 {radial[1]:.3f} mm，超过 C1 的 2 mm 限值。",
        "P0 保留原配准程序，未放宽 C1 限值。",
        "contact/report.json",
    )
    assert all(r["ok"] for r in dock.values())
    add(
        "DOCK02 DOCK03",
        "P0 方销",
        "原模型复跑",
        f"标称、组合与压力条件各 1 单均通过，轴向峰值最大 {max(r['peak_z_n'] for r in dock.values()):.3f} N。",
        "保留原插销接触判据。",
    )
    assert bottle["passed"] and stop["contacts"]
    add(
        "PICK07",
        "单臂岛 v2",
        "整机模型复跑",
        f"500 mL，摩擦系数 0.15。单侧最小承托力 {bottle['minHook']:.3f} N，归还末段误差 {bottle['finalError']:.3f} mm。",
        "保持当前暂用底座，需复核公差。",
    )
    add(
        "VOL11",
        "单臂岛 v2",
        "几何复跑",
        f"供液塔最小间隙 {bottle['towerGap']:.3f} mm，挡块反例在 {stop['end']:.3f} s 首次接触。",
        "只核对几何和接触，不能证明供给体积。",
    )
    assert car["passed"] and block["stop"] == "jam" and not gust["passed"]
    add(
        "STORE04 ERR05",
        "三车 v3",
        "保留失败",
        f"标称交接通过，堵塞在 {block['duration']:.3f} s 停机，侧推组已落座，因接触内衬未通过碰撞判据。",
        "保留横向扰动反例，不能按标称结果放行。",
    )
    assert (
        d["normal"]["ok"]
        and d["drawer_block"]["reason"] == "obstruction"
        and d["relock"]["reason"] == "no_ack"
    )
    add(
        "OPEN01 OPEN02 OPEN03 OPEN04",
        "P1",
        "原模型复跑",
        "常规门屉通过。抽屉挡块与回锁无确认均停止。",
        "优先用原 P1 门屉控制。",
    )
    for code, phase, key in [
        ("OPEN05", "开", "open_peak_N"),
        ("OPEN06", "合", "seat_peak_N"),
    ]:
        assert cap[key] > 6
        add(
            code,
            "P1",
            "力限冲突",
            f"P1 常规{phase}盖峰值 {cap[key]:.3f} N，C1 信号例的暂用上限为 6 N。",
            "载具、受力点与力通道待核，不合并规格。",
        )
    return pairs


def export():
    names = catalog()
    rows = evidence()
    out = io.StringIO()
    w = csv.DictWriter(
        out,
        fieldnames=["id", "action", "origin", "status", "detail", "decision", "source"],
        lineterminator="\n",
    )
    w.writeheader()
    w.writerows(dict(action=names[r["id"]], **r) for r in rows)
    return out.getvalue()


if __name__ == "__main__":
    (HERE / "compatibility.csv").write_text(export())
