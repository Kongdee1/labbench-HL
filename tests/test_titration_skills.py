"""滴定技能与固定工单程序的契约测试，只用仿真。"""
import pytest

from skills.contract import DONE, FAILED, REFUSED, RESULTS, UNCERTAIN, Refused
from skills.exclusion import reference
from skills.titration import TITRATION_SKILLS, titration_catalog, titration_digests
from skills.titration_order import TitrationBench, TitrationOrder, recipe_record, run_titration

def make(samples, **options):
    cited = tuple((s, reference(recipe_record(s))) for s in samples)
    return TitrationOrder("CH1-T", samples, **{"exclusions": cited, **options})


ORDER = make(("s1",))


def go(order=ORDER, seed=5, **options):
    options.setdefault("records", [recipe_record(s) for s in order.samples])
    bench = TitrationBench(order, seed, **options)
    return run_titration(order, bench), bench


def test_catalog_declares_a_full_contract():
    entries = titration_catalog()
    assert len(entries) == len(TITRATION_SKILLS) == 9
    for entry in entries:
        assert entry["summary"] and entry["requires"] and entry["ensures"]
        assert entry["evidence"] and entry["actions"]
        assert entry["results"] == list(RESULTS)
    assert all(len(v) == 16 for v in titration_digests().values())


def test_two_unknown_samples_are_reported_correctly():
    order = make(("s1", "s2"), controls=3)
    run, bench = go(order)
    assert run.status == DONE and set(run.values) == {"s1", "s2"}
    for name, value in run.values.items():
        assert value == pytest.approx(bench.truth[name], rel=0.01)


def test_a_bad_sample_does_not_withhold_the_good_one():
    run, bench = go(make(("s1", "s2"), controls=3), faults=("leak",), target="s1")
    assert run.status == UNCERTAIN and set(run.values) == {"s2"}
    assert run.values["s2"] == pytest.approx(bench.truth["s2"], rel=0.01)


@pytest.mark.parametrize("fault,status", [
    ("probe_drift", None), ("scale_bias", UNCERTAIN), ("leak", UNCERTAIN), ("probe_stuck", None),
    ("pump_stall", FAILED), ("undissolved", FAILED), ("swapped_vessel", UNCERTAIN),
    ("scales_disagree", UNCERTAIN), ("base_expired", REFUSED), ("trap_expired", REFUSED), ("control_wrong", UNCERTAIN), ("probe_fouled", FAILED)])
def test_faults_release_nothing(fault, status):
    for seed in range(2):
        run, _ = go(seed=seed, faults=(fault,))
        assert run.values == {} and run.status != DONE
        assert status is None or run.status == status


@pytest.mark.parametrize("options,reason", [
    ({"truth": {"s1": 0.2}}, "volume-limit"),
    ({"truth": {"s1": 1e-6}}, "curve-too-short"),
    ({"mixture": ((0.2, 6.3e-10),)}, "residual-weak-acid"),
    ({"probe_lag": 8.0}, "probe-too-slow")])
def test_unsuitable_samples_are_withheld(options, reason):
    run, _ = go(**options)
    assert run.values == {} and reason in run.reason


def test_dilute_sample_is_reported_with_the_larger_aliquot():
    run, _ = go(truth={"s1": 0.02})
    assert run.values == {}
    run, _ = go(make(("s1",), aliquot_ml=20.0), truth={"s1": 0.02})
    assert run.values["s1"] == pytest.approx(0.02, rel=0.01)


def test_every_bad_exclusion_record_refuses_the_order_before_moving():
    from experiments.chemistry.ch1.cases import TABLE, setup
    names = [n for n, (expect, *_) in TABLE.items() if n.startswith("evidence/") and expect == "stop"]
    reasons = set()
    for name in names:
        run = run_titration(*setup(name, 1))
        assert run.status == REFUSED and not run.results and run.reason.startswith("evidence:s1:"), name
        reasons.add(run.reason)
    assert len(names) == 13 and len(reasons) == 9


@pytest.mark.parametrize("share,pka", [(0.01, 11), (0.05, 12)])
def test_one_percent_of_pka11_and_five_percent_of_pka12_are_withheld(share, pka):
    for seed in range(3):
        run, _ = go(seed=seed, mixture=((share, 10 ** -pka),))
        assert run.values == {}


def test_strong_acid_is_handled_by_the_same_skill():
    run, bench = go(mixture=((1.0, 1e3),))
    assert run.values["s1"] == pytest.approx(bench.truth["s1"], rel=0.01)


@pytest.mark.parametrize("options", [
    {"blanks": 1}, {"replicates": 1}, {"controls": 1}, {"approved": False}, {"samples": ()},
    {"samples": ("s1", "s1")}, {"samples": ("KHP",)}, {"control_molar": 0.5},
    {"exclusions": ()}, {"aliquot_ml": 15.0}])
def test_incomplete_orders_are_refused_before_moving(options):
    order = make(**{"samples": ("s1",), **options})
    run, _ = go(order)
    assert run.status == REFUSED and not run.results


def test_one_bottle_serves_two_samples_but_not_three():
    make(("s1", "s2"), controls=3).check()
    run, _ = go(make(("s1", "s2", "s3"), controls=3))
    assert run.status == REFUSED and run.reason == "supply:base-insufficient"
    with pytest.raises(Refused):
        make(("s1", "s2")).check()


def test_evaporation_is_told_apart_from_a_leak():
    from experiments.chemistry.ch1.lab import mass_balance
    log = [(20.0 * i, 0.3 * i ** 0.5, 0.3 * i ** 0.5 - 5e-5 * 20 * i) for i in range(1, 30)]
    rate, leak, _ = mass_balance(log)
    assert rate == pytest.approx(5e-5) and abs(leak) < 1e-9
    leaking = [(t, loss, gain - 0.02 * loss) for t, loss, gain in log]
    assert mass_balance(leaking)[1] == pytest.approx(0.02)


def test_cup_and_bottle_stay_within_the_library_limits():
    order = make(("s1", "s2"), controls=3)
    run, bench = go(order, truth={"s1": 0.1, "s2": 0.1})
    assert run.status == DONE
    assert sum(c._lost for c in bench._cups.values()) <= 130
    assert max(c._volume for c in bench._cups.values()) <= 75


@pytest.mark.parametrize("fault", ["feeder_empty", "feeder_runaway"])
def test_feeder_faults_stop_or_leave_a_true_mass(fault):
    stopped = 0
    for seed in range(7):
        run, bench = go(seed=seed, faults=(fault,))
        stopped += run.status == FAILED
        for name, value in run.values.items():
            assert value == pytest.approx(bench.truth[name], rel=0.01)
    assert stopped


def test_dosing_is_refused_until_the_probe_is_rinsed():
    from skills.titration import TITRATION_SKILLS, titration_channel
    bench, channel = TitrationBench(ORDER, 1), titration_channel()
    assert TITRATION_SKILLS["check_probe"](bench, channel, vessel="cup-s1-1").ok
    dose = lambda: TITRATION_SKILLS["dose_to_endpoint"](bench, channel, vessel="cup-s1-1",
                                                       response_s=5.0, slope=1.0, offset_ph=0.0)
    result = dose()
    assert result.status == REFUSED and result.reason == "requires:probe-clean"
    assert TITRATION_SKILLS["clean_probe"](bench, channel, vessel="cup-s1-1").ok
    assert dose().ok


def test_an_overfilled_cup_is_replaced_once_and_stays_in_the_log():
    run, bench = go(seed=2, faults=("feeder_runaway",))  # this seed overfills exactly one cup
    bad = [r for r in run.results if r.reason == "solid-overshoot"]
    assert len(bad) == 1 and bad[0].status == FAILED and run.status == DONE
    assert run.values["s1"] == pytest.approx(bench.truth["s1"], rel=0.01)


@pytest.mark.parametrize("molar", [0.0205, 0.03, 0.1])
@pytest.mark.parametrize("ka", [6.3e-10, 1e-10, 1e-11])
def test_two_percent_of_a_very_weak_acid_is_never_reported(molar, ka):
    run, _ = go(truth={"s1": molar}, mixture=((0.02, ka),))
    assert run.status == UNCERTAIN and run.values == {}


def test_excess_bound_never_drops_below_the_noise_floor():
    from experiments.chemistry.ch1.tail import excess_bound
    assert excess_bound([1e-4] * 3, [1e-4] * 3, 1e-4, 1.65) > 1e-4


def test_case_list_is_complete_and_uses_the_shared_vocabulary():
    from experiments.chemistry.ch1.cases import CASES, GOOD, TABLE
    assert len(CASES) == len(TABLE) >= 77
    assert {expect for _, _, expect, _, _ in CASES} == set(GOOD) == {"finish", "stop", "safe"}
    assert all(note for *_, note in CASES)


@pytest.mark.parametrize("name", ["dose/clogged-tip", "base/carbonated-base", "probe/worn-slope",
                                  "env/stirrer-stopped", "rinse/dead-conductivity"])
def test_new_faults_release_nothing(name):
    from experiments.chemistry.ch1.cases import job
    assert job((name, 3))[0] == "stopped"


def test_a_short_tail_is_extended_and_never_crashes_the_order(monkeypatch):
    import skills.titration_order as module
    from experiments.chemistry.ch1.baseline import Stop
    def short(*a, **k):
        raise Stop("tail_too_short")
    monkeypatch.setattr(module, "late_uptake", short)
    run, _ = go()
    assert run.status == UNCERTAIN and run.reason == "tail-too-short" and run.values == {}
