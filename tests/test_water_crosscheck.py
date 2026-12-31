from dataclasses import replace

import pytest

from labbench.gravimetry import Evidence
from labbench.water_crosscheck import CrossStation
from labbench.water_gate import gate
from labbench.water_response import ResponseStation
from labbench.water_station import TASK

MAIN = Evidence("B1", 1_010_000, True, True, True)


@pytest.mark.parametrize(
    ("change", "veto"),
    [
        (dict(net_ug=1_009_000), None),
        (dict(net_ug=1_011_000), "conflict"),  # within 1 mg but disagrees on action
        (dict(net_ug=1_008_000), "conflict"),  # same action, inconsistent readings
        (dict(net_ug=None), "no_reference"),
        (dict(stable=False), "unstable"),
        (dict(clear_of_tool=False), "unstable"),
        (dict(observed_id="B2"), "inspect"),
        (dict(clean_exterior=False), "inspect"),
    ],
)
def test_agreement_is_symmetric(change, veto):
    other = replace(MAIN, **change)
    assert gate(TASK, MAIN, other, 1000) == gate(TASK, other, MAIN, 1000) == veto


def test_reference_is_observational_for_c():
    original = ResponseStation("false_over", 67, "C").run()
    instrumented = CrossStation("false_over", 67).run()
    for a, b in zip(original["frames"], instrumented["frames"], strict=True):
        assert a.items() <= b.items()
    assert instrumented["decision"] == "candidate"
    assert "mass_error" in instrumented["failures"]


@pytest.mark.parametrize(
    "profile", ["false_over", "bias", "offline", "reference_bias", "negative"]
)
def test_veto_leaves_receiver_untouched_and_purges_tool(profile):
    run = CrossStation(profile, 67, 1000).run()
    assert run["decision"] in ("no_reference", "conflict")
    assert run["failures"] and not run["corrections"] and not run["recovery"]
    end = run["frames"][-1]
    assert end["waste"] > 0 and end["tool"] == run["film_ug"]
    assert end["inside"] == run["frames"][run["checks"][0]["k"]]["inside"]
    assert not any(f["stage"] in ("dip", "trim", "recover") for f in run["frames"])


@pytest.mark.parametrize("stage", ["confirm", "verify", "inspect"])
def test_late_conflict_stops_recovery_or_final_acceptance(stage):
    class LateConflict(CrossStation):
        def tick(self, **kwargs):
            super().tick(**kwargs)
            if self.phase == stage:
                self.reference = replace(
                    self.reference, net_ug=self.reference.net_ug + 30000
                )

    run = LateConflict("over", 67, 1000).run()
    assert run["decision"] != "candidate"
    assert bool(run["recovery"]) == (stage != "confirm")
    assert run["frames"][-1]["blocked"] == "conflict"


def test_common_bias_remains_observable_to_auditor_only():
    run = CrossStation("common", 67, 1000).run()
    assert run["decision"] == "candidate" and "mass_error" in run["failures"]
    assert run["recovery"] > 0
