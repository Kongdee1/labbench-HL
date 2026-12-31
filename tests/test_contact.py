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
