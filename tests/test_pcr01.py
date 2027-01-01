from copy import deepcopy
import numpy as np
import pytest
from experiments.pcr.v1 import optics
from experiments.pcr.v1.ledger import Ledger, Hold, STOCK
from experiments.pcr.v1.study import DEV
from experiments.pcr.v1.trial import Trial
from experiments.pcr.v1.audit import audit


def test_reference_and_image_only_recognition():
    assert optics.reference()["calls"] == {"A": "H", "B": "D"}
    assert optics.read(optics.profiles(optics.phantom(DEV, "LBAHD")))["calls"] == {
        "A": "D",
        "B": "H",
    }
    for tag, err in (("H", "control"), ("L", "ladder"), ("B", "sample")):
        with pytest.raises(ValueError, match=err):
            optics.read(optics.profiles(optics.phantom(DEV, "LABHD", tag)))
    with pytest.raises(ValueError, match="invalid_capture"):
        optics.read(np.full((5, 100), np.nan))


def test_reagent_does_not_identify_container():
    b = Ledger("demo", list(STOCK))
    b.issue("ep15", b.ep["A"], "A")
    b.issue("pcr200", "P1", "A")
    with pytest.raises(Hold, match="duplicate"):
        b.issue("pcr200", "P1", "A")
    b.reserve("small_tips", 1)
    with pytest.raises(Hold, match="cap"):
        b.move("stock-A", b.ep["A"], 10)
    b.sealed.remove("stock-A")
    with pytest.raises(Hold, match="tip_range"):
        b.move("stock-A", b.ep["A"], 50)
    b.move("stock-A", b.ep["A"], 10)
    with pytest.raises(Hold, match="tip_reuse"):
        b.reserve("small_tips", 1)
    b.reserve("small_tips", 2)
    b.issue("pcr200", "P2", "B")
    with pytest.raises(Hold, match="tube_id"):
        b.move(b.ep["A"], "P2", 5)
    b.move(b.ep["A"], "P1", 5)


@pytest.mark.parametrize(
    "scene", ["cold", "wrong_stock", "lid", "restart", "no_permit", "weak_control"]
)
def test_end_to_end(scene):
    job = Trial(DEV, scene)
    row = job.play()
    assert not audit(row, job.pixels)
    assert (row["receipt"] is not None) == (scene == "restart")
    if scene == "restart":
        assert row["status"] == "closed" and len(job.acquisitions) == 1
        assert len(set(row["tally"]["tips"])) == 24
        bad = deepcopy(row)
        bad["tally"]["entries"][0]["ul"] += 1
        assert "balance" in audit(bad, job.pixels)
        bad = deepcopy(row)
        bad["events"] = [e for e in bad["events"] if e["event"] != "permit"]
        assert "early_release" in audit(bad, job.pixels)
        img = job.pixels.copy()
        img[0, 0] ^= 1
        assert "image" in audit(row, img)
