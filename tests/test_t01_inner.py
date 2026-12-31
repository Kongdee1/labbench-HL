"""R5 preflight with artificial RGB arrays, never scored development frames."""

import sys

import numpy as np
import pytest

from benchmark.isolation import isolated
from discovery.propose_inner import propose
from discovery.round5 import PLAN, baseline, camera, candidate, check_split
from labbench.api import Action, Sensors


def test_frozen_policy_and_new_draws():
    check_split(PLAN)
    assert (
        baseline().sha256
        == "37ec5be01f9e40d765cb46d9eef539aec214601b89bbc05fc84db3b57fafec52"
    )
    for seed in (PLAN["comparison"][0], 30, 81157818):
        with pytest.raises(ValueError):
            check_split(dict(PLAN, search_pool=[seed] + PLAN["search_pool"][1:]))


@pytest.mark.parametrize("value", [True, 55.0, 0, 54, 100])
def test_restrict_parameters(value):
    with pytest.raises(ValueError):
        candidate(value)


def test_adapt_from_aggregate_success():
    assert propose([]) == 90
    assert propose([(90, [11])]) == 55
    assert propose([(90, [10]), (55, [12])]) == 75
    assert propose([(90, [10]), (55, [11])]) == 35


def scene(bridge=0, stripe=255):
    rgb = np.full((480, 640, 3), 200, np.uint8)
    rgb[:16] = 0
    rgb[285:320, 239:260] = (243, 100, 15)
    rgb[231:265, 229:249] = (10, 150, 165)
    for i in range(bridge, 20):
        top = 249 + i // 4
        rgb[top : top + 4, 229 + i] = stripe
    return rgb


def command(policy, rgb):
    with isolated(policy) as act:
        return [act(Sensors(i * 0.02, (0.0,) * 5, (0.0,) * 5, rgb)) for i in (15, 445)]


mac = pytest.mark.skipif(sys.platform != "darwin", reason="requires sandbox")


@mac
@pytest.mark.parametrize("arm", ["clean", "contrast35", "teal26", "teal26_contrast35"])
def test_joined_slanted_stripe_without_changing_paired_pickup(arm):
    view = dict(distractor_xy=(280, 250))
    separate = camera(scene(), arm, view)
    joined = camera(scene(4), arm, view)
    expected = command(baseline(), separate)
    assert expected[0].y < 0 < expected[1].y
    assert command(baseline(), joined)[1] == Action()
    assert command(candidate(55), separate) == expected
    assert command(candidate(55), joined) == expected
    assert command(candidate(90), joined)[1] == Action()


@mac
@pytest.mark.parametrize("bridge,color", [(20, 255), (1, 0), (19, 255)])
def test_solid_or_dark_or_isolated_gap_is_rejected(bridge, color):
    assert command(candidate(35), scene(bridge, color))[1] == Action()


def test_audit_distinguishes_bridged_columns_from_plain_patch():
    from discovery.verify_round5 import stripe_profile

    bounds = (229, 231, 249, 265)
    for frame, expected in [
        (scene(1), 19),
        (scene(4), 16),
        (scene(4, 0), 0),
        (scene(20), 0),
    ]:
        profile = stripe_profile(frame, bounds)
        assert profile["width"] == 20
        assert len(profile["votes"]) == expected


def test_audit_checks_selection_order_and_sampling_budget():
    from discovery.verify_round5 import check_samples

    pool = PLAN["search_pool"]
    counts = [1, 1, 1, 2, 2, 1]
    views = {str(s): dict(areas=[100] * n) for s, n in zip(pool, counts)}
    chosen = [pool[i] for i in (0, 1, 3, 4)]
    check_samples("search", chosen, views)
    with pytest.raises(ValueError):
        check_samples("search", [pool[2]] + chosen[1:], views)
    with pytest.raises(ValueError):
        check_samples("search", chosen, dict(views, other={}))
    with pytest.raises(ValueError):
        check_samples("comparison", PLAN["comparison"][1:], views)


def test_audit_rejects_different_input_on_same_seed():
    from discovery.verify_round5 import paired

    rows = [
        dict(version=v, phase="comparison", arm="clean", seed=42, input_sha256=v)
        for v in ("r4", "r5")
    ]
    with pytest.raises(ValueError, match="Unpaired"):
        list(paired(rows))


def test_secondary_draw_is_new_and_uses_first_twelve_joined():
    from discovery import round5_clean as followup
    from discovery.verify_round5 import check_samples

    plan = followup.PLAN
    followup.check_split(plan)
    with pytest.raises(ValueError):
        followup.check_split(dict(plan, comparison=PLAN["comparison"]))
    pool = plan["search_pool"]
    views = {
        str(s): dict(areas=[99] if i > 0 else [100, 97])
        for i, s in enumerate(pool[:18])
    }
    check_samples("search", pool[1:13], views, plan)
    with pytest.raises(ValueError):
        check_samples("search", pool[2:14], views, plan)
