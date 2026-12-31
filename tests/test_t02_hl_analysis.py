import csv

import pytest

from experiments.t02_hl import analyze


def trials():
    for group in analyze.GROUPS:
        for version in ("h0", "b2", "h3"):
            for seed in (reversed(range(4)) if version == "b2" else range(4)):
                ok = seed in {"h0": (0,), "b2": (0, 1), "h3": (1, 2)}[version]
                yield dict(
                    group=group, version=version, seed=seed, success=int(ok),
                    reason="ok" if ok else ("incomplete" if seed == 3 else "force_limit"),
                    attempts=1 + (seed == 3), retry=int(seed == 3), blocked=0,
                    steps=100 if ok else 200, seconds=2 if ok else 4,
                    peak_z_n=1 if ok else 16, best_mm=21, error_at_hold="",
                    first_peak_mm=0, trace_sha256="a" * 64,
                )


def run(tmp_path, rows, b="b2", c="h3"):
    path, output = tmp_path / "scores.csv", tmp_path / "results"
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    analyze.main([str(path), str(output), "--a", "h0", "--b", b, "--c", c, "--n", "4"])

    def read(name):
        with (output / name).open(newline="") as file:
            return list(csv.DictReader(file))

    return read("summary.csv"), read("paired.csv")


def test_pairs_by_seed_and_includes_failures(tmp_path):
    summary, paired = run(tmp_path, list(trials()))
    assert len(summary) == len(paired) == 21
    a = summary[0]
    assert (a["arm"], a["successes"], a["violations"], a["retries"]) == ("A", "1", "2", "1")
    assert float(a["mean_seconds"]) == 3.5
    assert float(a["peak_z_n"]) == 16
    assert float(paired[0]["delta_pp"]) == 25
    cb = paired[2]
    assert (cb["arm"], cb["other"], cb["concordant"]) == ("C", "B", "2")
    assert cb["wins"] == cb["losses"] == cb["both_ok"] == cb["both_failed"] == "1"
    with pytest.raises(FileExistsError):
        run(tmp_path, list(trials()))


def test_shared_policy_uses_one_set_of_trials(tmp_path):
    rows = [r for r in trials() if r["version"] == "h0"]
    summary, paired = run(tmp_path, rows, "h0", "h0")
    assert len(summary) == len(paired) == 21
    assert all(r["n"] == "4" and r["successes"] == "1" for r in summary)
    assert all(r["concordant"] == "4" and float(r["mcnemar_p"]) == 1 for r in paired)


def test_statistics():
    assert analyze.wilson(5, 10) == pytest.approx((0.23659309, 0.76340691))
    assert analyze.wilson(0, 40)[0] == 0
    assert analyze.wilson(40, 40)[1] == pytest.approx(1)
    assert analyze.mcnemar(6, 0) == 0.03125
    assert analyze.mcnemar(1, 7) == analyze.mcnemar(7, 1) == 18 / 256
    ok = analyze.Outcome(1, False, 0, 1, 5)
    fail = ok._replace(success=0)
    assert analyze.summarize([ok] * 297 + [fail] * 3)["pass_99"] == 1
    assert analyze.summarize([ok] * 296 + [fail] * 4)["pass_99"] == 0


@pytest.mark.parametrize("change", [
    {"seed": 1}, {"seed": 4}, {"version": "b1"}, {"group": "other"},
    {"success": 0}, {"reason": ""}, {"success": 2}, {"retry": 1},
    {"seconds": "nan"}, {"steps": 101}, {"seconds": 31, "steps": 1550},
    {"trace_sha256": "z" * 64}, {"peak_z_n": "inf"},
])
def test_bad_records_never_produce_outputs(tmp_path, change):
    rows = list(trials())
    rows[0].update(change)
    with pytest.raises(ValueError):
        run(tmp_path, rows)
    assert not (tmp_path / "results").exists()


def test_reject_missing_records_and_groupwise_replacement(tmp_path):
    rows = list(trials())
    with pytest.raises(ValueError, match="incomplete"):
        run(tmp_path, rows[:-1])
    for row in rows:
        if row["group"] == "square":
            row["seed"] += 10
    with pytest.raises(ValueError, match="unpaired"):
        run(tmp_path, rows)
