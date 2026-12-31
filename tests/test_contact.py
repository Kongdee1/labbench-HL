import pytest
from experiments.contact.cells import Dock, Grip
from experiments.contact.engine import episode, sandbox
from labbench.api import Action


def test_dock_pass_requires_dwell_and_withdrawal():
    with Dock(5, "near") as d:
        for _ in range(39):
            d.apply(Action(z=0.010))
        assert not d.seated and not d.finished()
        for _ in range(12):
            d.apply(Action(z=0.010))
        assert d.seated and not d.finished()
        for _ in range(22):
            d.apply(Action(z=0.05))
        assert d.finished() and d.result()["success"]


def test_contact_guard_and_overforce():
    with Dock(12, "wide") as d:
        for _ in range(40):
            d.apply(Action(0.009, 0, 0.031))
        assert d.blocked and not d.fault and not d.seated
        d.apply(Action(0.010, 0, 0.031))
        assert d.fault == "loaded_translation"
    with Dock(12, "wide") as d:
        for _ in range(40):
            d.apply(Action(0.009, 0, 0.005))
        assert d.fault == "force_limit" and not d.result()["success"]


def test_empty_lift_fails():
    with Grip(7, "outage") as g:
        assert g.photo() is None
        for _ in range(20):
            g.apply(Action(gap=0.020))
        assert not g.result()["success"] and g.tries == 1
        with pytest.raises(ValueError):
            g.apply(Action(0.25))


def test_controllers_cannot_read_files_or_simulation():
    src = b"""
def run(cue):
    import sys
    assert 'mujoco' not in sys.modules
    try: open('/etc/hosts')
    except PermissionError: pass
    else: raise AssertionError
    obs=yield Action()
    assert not hasattr(obs,'objects')
"""
    with sandbox(src) as ch, Dock(8, "near") as d:
        episode(d, ch)
        assert d.steps == 1


def test_side_loaded_probe_retries_without_relaxing_clearance():
    from experiments.contact.engine import policy

    with sandbox(policy("dock", "search")) as ch, Dock(1685356778, "offset") as cell:
        episode(cell, ch)
        assert cell.tries > 3 and cell.result()["success"]


def test_rgb_loss_requires_actual_second_closure():
    from experiments.contact.engine import policy

    with sandbox(policy("grip", "retry")) as ch, Grip(7, "outage") as cell:
        episode(cell, ch)
        assert cell.first_peak < 0.001
        assert cell.tries == 2 and cell.result()["success"]
        assert cell.photos[0] is None and cell.photos[1] is not None


def test_movie_refuses_existing_output_before_encoding(tmp_path):
    from experiments.contact.movie import movie

    out = tmp_path / "existing.mp4"
    out.write_bytes(b"unchanged")
    with pytest.raises(FileExistsError):
        movie("dock", out)
    assert out.read_bytes() == b"unchanged"
