"""The part models read the library, and the library decides what they do."""

import json
from pathlib import Path

import pytest

mj = pytest.importorskip("mujoco")

from experiments.parts.v1.seat import CENTRE, Seat, heights  # noqa: E402
from experiments.parts.v1.septum import Puncture  # noqa: E402
from experiments.parts.v1.spec import Spec  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def spec():
    return Spec()


def test_every_value_comes_from_the_library(spec):
    with pytest.raises(KeyError):
        spec.get("seat.invented_mm")
    spec.get("seat.span_mm")
    assert spec.used == {"seat.span_mm": "derived"}


def test_sources_are_reported_so_a_result_can_say_what_it_rests_on(spec):
    Seat(spec).points()
    Puncture(spec).push()
    kinds = spec.provenance()
    assert set(kinds) <= {"measured", "datasheet", "derived", "assumed"}
    assert "septum.puncture_force_n" in spec.assumed()


def test_the_seat_has_six_contact_points_not_five(spec):
    """Two vees and a flat would be five, leaving one freedom. Cone plus vee plus flat is six."""
    model = Seat(spec).model()
    names = {mj.mj_id2name(model, mj.mjtObj.mjOBJ_GEOM, i) for i in range(model.ngeom)}
    assert {"socket0", "socket1", "socket2", "rod-1", "rod1", "flat"} <= names


def test_all_three_features_hold_the_carrier_at_one_height():
    h = heights()
    assert h["socket_z"] == pytest.approx(h["rod_z"])
    assert h["flat_z"] < CENTRE


def test_the_carrier_settles_in_the_same_place_every_time(spec):
    out = Seat(spec, lift=0.5, shift=0.3, yaw=0.3).repeatability(seeds=range(701, 705))
    assert out["seated"] == 4
    assert out["spread_mm"]["y"] < 0.02
    assert out["tilt_max_deg"] < 0.5


def test_gravity_alone_does_not_pull_the_carrier_home(spec):
    """Recorded because it is a requirement on the placing skill, not a passing grade."""
    out = Seat(spec, lift=0.5).capture(offsets=(0.1, 0.4))
    assert out["capture_mm"] <= 0.4


def test_a_sideways_dither_pulls_it_home_from_further_out(spec):
    seat = Seat(spec, lift=0.5)
    assert abs(seat.dither(-0.8, force_n=0.6)["after_mm"]) < 0.01
    assert abs(seat.dither(-0.8, force_n=0.0)["after_mm"]) > 0.1


def test_the_needle_goes_through_at_the_puncture_force(spec):
    run = Puncture(spec).push()
    assert run["outcome"] == "through"
    assert run["peak_force_n"] == pytest.approx(run["puncture_force_n"], abs=0.2)


def test_a_needle_that_would_buckle_stops_before_it_is_through(spec):
    run = Puncture(spec).push(force_limit=3.0)
    assert run["outcome"] == "stopped"
    assert run["peak_force_n"] <= 3.2


def test_the_seal_is_marked_untrusted_past_its_allowed_punctures(spec):
    out = Puncture(spec).series()
    assert [r["sealed"] for r in out["runs"]][: out["allowed"]] == [True] * out["allowed"]
    assert out["runs"][-1]["sealed"] is False


def test_the_needle_guide_keeps_the_axial_limit_below_buckling(spec):
    """38 mm of free needle buckles at about 3.9 N, under the 8 N upper puncture force."""
    values = json.loads((ROOT / "library/parts/lab-v1-sim.json").read_text())["parameters"]
    assert values["needle.free_length_mm"]["value"] == 12.0
    assert spec.get("needle.axial_force_limit_n") >= spec.get("septum.puncture_force_n", pick="high")


def test_the_tube_rides_out_with_the_needle_unless_the_holder_holds_it(spec):
    from experiments.parts.v1.holder import Holder

    need = Holder(spec).needed()
    assert need["ratio"] > 100  # drag beats the tube's own weight by two orders of magnitude
    assert Holder(spec, retention_n=0.0).withdraw(drag_n=2.0)["left_the_bore"] is True
    held = Holder(spec, retention_n=need["required_n"]).withdraw(drag_n=2.0)
    assert held["stayed"] is True


def test_the_weighing_path_is_cup_to_pan_and_nothing_else(spec):
    from experiments.parts.v1.cup import Pan

    out = Pan(spec).compare()
    assert abs(out["collar_clear"]["error_mg"]) < 1.0  # the clear collar adds no weight
    worst = out["interference_analytic_on_a_real_cell"][0]["false_weight_mg"]
    assert worst > 1000 * out["readability_mg"]  # one micron of contact ruins the reading


def test_the_one_way_boundary_has_no_way_back(spec):
    """Checked by walking every reachable state, not by trusting the procedure."""
    from experiments.parts.v1.boundary import report

    out = report(spec)
    assert out["states"] > 1
    assert out["violations"] == {
        "both_doors_open": 0,
        "returned_after_post": 0,
        "left_the_chute": 0,
    }


def test_the_chute_passes_a_sealed_plate_and_stops_a_loaded_carrier(spec):
    from experiments.parts.v1.boundary import geometry

    geo = geometry(spec)
    assert geo["chute_passes_a_sealed_plate"] is True
    assert geo["chute_blocks_a_loaded_carrier"] is True
    assert geo["port_passes_the_needle"] is True


def test_injecting_an_interlock_fault_breaks_the_boundary(spec):
    """A check that nothing can break is a check that proves nothing."""
    from experiments.parts.v1.boundary import with_faults

    out = with_faults(spec)
    assert sum(out["clean"]["violations"].values()) == 0
    assert out["outer_sensor_stuck_closed"]["violations"]["both_doors_open"] > 0
    assert out["lock_forgets_history"]["violations"]["returned_after_post"] > 0


def test_the_carrier_is_actually_held_before_it_is_lowered(spec):
    """Guards the bug this model had: the carrier must not fall in before the jaws matter.

    The first version started the carrier loose above the seat with the tool at its rest pose,
    so it dropped into the seat within 0.1 s and every tolerance figure measured a free drop.
    """
    from experiments.parts.v1.place import Place

    place = Place(spec)
    assert place.carried_height_mm((0.5, 0.0)) > place.CARRY_MM - 3.0


def test_placing_holds_only_inside_the_registered_cradle(spec):
    from experiments.parts.v1.place import Place

    place = Place(spec)
    cradle = spec.get("seat.cradle_mm")
    assert place.run((cradle, 0.0), dither=False)["seated"] is True
    assert place.run((cradle * 5, 0.0), dither=False)["seated"] is False


def test_a_dither_does_not_rescue_a_placement_past_the_cradle(spec):
    """With the jaws clamped the gantry's command is the carrier's position."""
    from experiments.parts.v1.place import Place

    out = Place(spec).compare((spec.get("seat.cradle_mm") * 3, 0.0))
    assert all(run["seated"] is False for run in out.values())
    # None of the four orderings recovers it, and the spread between them stays small next to
    # the error being recovered: the dither is not what decides this.
    spread = max(abs(run["x_mm"]) for run in out.values()) - min(abs(run["x_mm"]) for run in out.values())
    assert spread < spec.get("seat.cradle_mm") / 5


def test_a_symmetric_socket_is_what_widens_the_capture_not_the_chamfer(spec):
    """The reason the seat became a cone: a three-ball socket has a narrow direction."""
    from experiments.parts.v1.place import Place

    cone = Place(spec).cradle(steps=(0.3, 0.5, 1.0))["worst_mm"]
    trihedral = Place(spec, socket_balls=3).cradle(steps=(0.3, 0.5, 1.0))["worst_mm"]
    assert trihedral <= spec.get("seat.cradle_trihedral_mm")
    assert cone >= spec.get("seat.place_mm")
    # Clocking the three balls only moves the narrow direction around.
    for clock in (30.0, 60.0):
        turned = Place(spec, socket_balls=3, socket_clock_deg=clock)
        assert turned.cradle(steps=(0.3, 0.5, 1.0))["worst_mm"] <= trihedral


def test_the_seat_runs_at_the_registered_friction(spec):
    """A seat left at the cell XML's default 0.9 can never pull the carrier home."""
    import mujoco as mj

    model = Place_model(spec)
    geom = mj.mj_name2id(model, mj.mjtObj.mjOBJ_GEOM, "socket0")
    assert model.geom_friction[geom][0] == spec.get("seat.friction_steel")


def Place_model(spec):
    from experiments.parts.v1.place import Place

    return Place(spec).model()


def test_seating_cannot_be_inferred_from_the_placement_command(spec):
    """Why seat-witness exists: the gantry scatters wider than the seat recovers."""
    # The chain closes only because the socket became a cone: the trihedral figure does not
    # cover the gantry's scatter, which is why seat-witness has to read the result anyway.
    assert spec.get("seat.place_mm") <= spec.get("seat.cradle_mm")
    assert spec.get("seat.place_mm") > spec.get("seat.cradle_trihedral_mm")
    assert spec.get("seat.place_mm") > spec.get("seat.capture_mm")


def test_an_off_centre_needle_bends_on_the_rim_instead_of_piercing(spec):
    from experiments.parts.v1.septum import Puncture, aim

    out = aim(spec, offsets=(0.0, 1.3, 1.6))
    assert out["sweep"][0]["outcome"] == "through"
    assert out["sweep"][-1]["outcome"] == "bent"
    assert out["aim_tolerance_mm"] == 1.3
    bent = Puncture(spec, offset_mm=2.0).push()
    assert bent["outcome"] == "bent"
    assert bent["side_force_n"] >= spec.get("needle.bend_limit_n", pick="low")


def test_aiming_and_seating_are_checked_separately(spec):
    """They were the other way round while the cradle was wrong, so keep the relation explicit."""
    assert spec.get("needle.aim_tolerance_mm") > spec.get("seat.cradle_mm")
    assert spec.get("needle.aim_tolerance_mm") > spec.get("seat.place_mm")
