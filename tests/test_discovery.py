import sys

import pytest

from discovery.propose import propose
from discovery.run import ROUNDS, candidate, wilson


def test_feedback_changes_next_proposal_and_ties_keep_first():
    assert propose([(20, [1]), (26, [2])]) == 32
    assert propose([(20, [1]), (26, [1])]) == 14
    history = []
    for index in range(ROUNDS):
        mm = propose(history)
        history.append((mm, [index]))
    assert len({candidate(mm).sha256 for mm, _ in history}) == ROUNDS
    assert wilson(0, 3)[1] == pytest.approx(0.5615, abs=0.001)


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS sandbox required")
def test_optimizer_works_in_sandbox():
    from discovery.run import propose as restricted

    history = [(20, [0]), (26, [1])]
    assert restricted(history) == propose(history)


def test_archived_report_rejects_incomplete_trials(tmp_path):
    import json

    from discovery.verify import verify
    from benchmark.t01 import VERSION

    report = tmp_path / "report.json"
    partial = {"version": VERSION, "track": "development/sensors", "iterations": []}
    report.write_text(json.dumps(partial))
    with pytest.raises(ValueError, match="incomplete"):
        verify(tmp_path, report)
