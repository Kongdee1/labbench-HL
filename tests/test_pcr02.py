"""Public dry-fixture regression and adversarial replay checks."""

from copy import deepcopy
import pytest

from experiments.pcr.v2.audit import audit, compare, FAULTS, probe_checks, trace
from experiments.pcr.v2.cell import Cell, perturb
from experiments.pcr.v2.model import DT, STEP, SPEC
from experiments.pcr.v2.study import DEV, base, probe, rows, trial


@pytest.mark.parametrize("kind", SPEC["inserts"])
@pytest.mark.parametrize("fault", FAULTS)
def test_contacts_and_mechanical_stops(kind, fault):
    r, tracks, _ = probe((DEV, kind, fault))
    assert r["checks"] == []
    assert r["operations"][-1]["reason"] == FAULTS[fault]
    if fault == "gap":
        assert tracks[-1][:, 3].max() < 0.0001
        assert r["operations"][-1]["phases"][-1][1] == "grasp"
    if fault == "shim":
        assert tracks[-1][-1, 25] > 0.005
        assert r["operations"][-1]["angle"] > 1
    if fault == "normal":
        assert r["steps"] == sum(len(f) - 1 for f in tracks)
        corrupted = deepcopy(tracks)
        corrupted[1][0, 3] += 0.00001
        assert "discontinuity" in probe_checks(r, corrupted)
        for i, phase, col, error in [
            (0, "carry", 20, "grip"),
            (0, "free", 23, "unsupported"),
            (1, "held", 8, "rebound"),
            (2, "sealed", 22, "rim"),
        ]:
            op = r["operations"][i]
            f = tracks[i].copy()
            t = {stage: t for t, stage in op["phases"]}[phase]
            f[t + 3, col] = 0
            assert error in trace(op, f)
        f = tracks[2].copy()
        f[:, 24] = 0
        assert "tool_contact" in trace(r["operations"][2], f)


def test_free_joint_and_passive_hinge():
    c = Cell("ep15", perturb(DEV, "EP1"))
    assert c.m.neq == 0 and c.m.opt.timestep == STEP == DT / 4
    assert c.m.joint("flip").id not in c.m.actuator_trnid[:, 0]
    with pytest.raises(ValueError, match="predecessor"):
        next(c.run("open"))
    list(c.run("place", "gap"))
    with pytest.raises(ValueError, match="predecessor"):
        next(c.run("open"))


@pytest.mark.parametrize("scene", ["normal", "lid"])
def test_public_pair_and_action_boundaries(scene):
    r, tracks, proof = trial((DEV, scene, False))
    ref = next(x for x in rows(base.HERE / "development") if x["scene"] == scene)
    paired = compare(r, ref)
    assert not paired["checks"] and not paired["differences"]
    if scene == "normal":
        assert (paired["placed"], paired["opened"], paired["closed"]) == (11, 22, 22)
        assert r["receipt"] == ref["receipt"] and r["image"] in proof
    else:
        assert paired["v1_only_sealed"] == "P4" and not r["run"] and not r["receipt"]
        assert r["operations"][-1]["reason"] == "obstruction"
        r["tally"]["sealed"].append("P3")
        assert "false_seal" in audit(r, None, tracks)
        next(e for e in r["events"] if e["event"] == "contact_end")["t"] += 1
        assert "coupling" in audit(r, None, tracks)
