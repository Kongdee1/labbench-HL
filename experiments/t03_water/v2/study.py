"""Reproduce paired synthetic development trials and separate offline examples."""

from pathlib import Path
from hashlib import sha256
from importlib.metadata import version
from statistics import mean
import json
import platform
import csv

from labbench import gravimetry, water_station, water_response as sim

HERE = Path(__file__).resolve().parent
PAIRS = [(p, "CB") for p in sim.EXTRA] + [(p, "BA") for p in sim.PROFILES]


def observe(run):
    end = run["frames"][-1]
    return dict(
        scenario=run["scenario"],
        rule=run["rule"],
        seed=run["seed"],
        passed=int(not run["failures"]),
        false_candidate=int(bool(run["failures"]) and run["decision"] == "candidate"),
        decision=run["decision"],
        failures="|".join(run["failures"]),
        time_s=run["simulation_s"],
        wait_s=run["wait_s"],
        first_ug=run["first"],
        corrections=len(run["corrections"]),
        requests_ug="|".join(map(str, run["corrections"])),
        recovery_request_ug=run["recovery"],
        recovered_ug=end["recovered"],
        waste_ug=end["waste"],
        tool_ug=end["tool"],
        rim_ug=end["rim"],
        final_reading_ug=end["reading"],
        error_ug=end["inside"] - sim.TASK.target_ug,
        gain=run["gain"],
        tau_s=run["tau_s"],
        film_ug=run["film_ug"],
    )


def summarize(rows):
    result = {}
    for profile, rules in PAIRS:
        pair = {}
        for rule in rules:
            subset = [r for r in rows if r["scenario"] == profile and r["rule"] == rule]
            assert [r["seed"] for r in subset] == list(range(12))
            pair[rule] = dict(
                passed=sum(r["passed"] for r in subset),
                rejected=sum(r["decision"] != "candidate" for r in subset),
                false_candidate=sum(r["false_candidate"] for r in subset),
                mean_abs_error_mg=round(
                    mean(abs(r["error_ug"]) for r in subset) / 1000, 3
                ),
                **{
                    "mean_" + key: round(mean(r[key] for r in subset), 4)
                    for key in (
                        "time_s",
                        "wait_s",
                        "corrections",
                        "recovered_ug",
                        "waste_ug",
                    )
                },
            )
        pair["delta_s_" + rules[0] + "_minus_" + rules[1]] = round(
            pair[rules[0]]["mean_time_s"] - pair[rules[1]]["mean_time_s"], 4
        )
        result[profile] = pair
    return result


def main():
    rows = [
        observe(sim.ResponseStation(p, seed, r).run())
        for p, rules in PAIRS
        for seed in range(12)
        for r in rules
    ]
    examples = [
        sim.ResponseStation(p, 42, r).run() for p, rules in PAIRS for r in rules
    ]
    runs, trace = HERE / "runs.csv", HERE / "traces.json"
    with runs.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    trace.write_text(json.dumps(examples, separators=(",", ":"), allow_nan=False))
    files = [Path(m.__file__) for m in (sim, water_station, gravimetry)] + [
        Path(__file__),
        HERE / "PROTOCOL.md",
        HERE / "WASTE.md",
        HERE.parent / "package-lock.json",
        runs,
        trace,
    ]
    report = dict(
        track="T03 synthetic water development only",
        policy="ResponseStation v2 / A fixed, B wait, C wait and recover",
        seeds=list(range(12)),
        trials=len(rows),
        illustration_seed=42,
        python=platform.python_version(),
        dependencies={k: version(k) for k in ("mujoco", "numpy")},
        sha256={p.name: sha256(p.read_bytes()).hexdigest() for p in files},
        summary=summarize(rows),
        examples=list(map(observe, examples)),
    )
    (HERE / "record.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
