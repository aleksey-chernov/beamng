import pytest

from stunts import ramp_jump
from stunts.ramp_jump import takes
from stunts.ramp_jump.cars import load_cars
from stunts.ramp_jump.film import CATCH_UP, _capture
from stunts.ramp_jump.landing import describe, landed
from stunts.ramp_jump.tune import filming_time_scale, parse_request
from stunts.studio import paths
from stunts.studio.errors import StuntError

STUNTS = ["corkscrew", "bus"]


PLAN = {"speeds": {"covet": 24.9}, "lines": {"covet": [-0.6, 0.1]}}


def jump(roll: float, pitch: float = 0) -> dict:
    ground = {"x": 0, "z": 0.5, "vy": 25, "vz": 0, "roll": 0, "pitch": 0, "damage": 0}
    ramp = ground | {"t": 0, "y": 0}
    air = ground | {"t": 1, "y": 30}
    end = ground | {"t": 3, "y": 80, "roll": roll, "pitch": pitch, "damage": 900}
    return {"lip": {"y": 14}, "samples": [ramp, air, end]}


@pytest.mark.parametrize(
    ("roll", "pitch", "verdict"),
    [
        pytest.param(352, -4, "LANDED x1", id="full roll"),
        pytest.param(180, 0, "failed", id="half roll, on the roof"),
        pytest.param(2, 0, "failed x0", id="no roll"),
        pytest.param(360, 60, "failed x1", id="crash on the nose"),
        pytest.param(330, 0, "failed x1", id="crash on the side"),
        pytest.param(720, 0, "failed x2", id="one roll too many"),
    ],
)
def test_only_one_full_roll_onto_the_wheels_lands(roll, pitch, verdict):
    recording = jump(roll, pitch)
    assert landed(recording) is verdict.startswith("LANDED")
    assert describe(recording).startswith(verdict)


def test_frame_at_follows_slow_motion():
    take = {"cuts": [["roadside", {}], ["underlip", {"slow": 0.5}]]}
    recording = {"cuts": [{"frame": 0, "t": 1.0}, {"frame": 30, "t": 2.0}]}
    assert takes.frame_at(take, recording, 1.5, fps=30) == 15
    assert takes.frame_at(take, recording, 2.0, fps=30) == 30
    assert takes.frame_at(take, recording, 2.5, fps=30) == 60


@pytest.mark.parametrize("stunt", STUNTS)
def test_trailer_uses_known_cameras_cars_and_speeds(stunt):
    trailer = paths.load(stunt, "trailer.json")
    speeds = paths.load(stunt, "stunt.json")["speeds"]
    cars = load_cars()
    for take in trailer["takes"]:
        assert take["car"] in cars
        assert {camera for camera, _ in take["cuts"]} <= {*trailer["cameras"], "skip"}
        if takes.must_land(take) or "speed" not in take:
            assert take["car"] in speeds, take["name"]


def test_tuning_accepts_an_untuned_car_only_with_a_speed():
    assert parse_request("covet", PLAN) == (
        "covet",
        24.9,
        {"offsetX": -0.6, "steerLeft": 0.1},
        True,
    )
    assert parse_request("van=26.5", PLAN) == ("van", 26.5, {"offsetX": 0, "steerLeft": 0}, False)
    assert parse_request("covet=25@-0.5,0.2", PLAN) == (
        "covet",
        25,
        {"offsetX": -0.5, "steerLeft": 0.2},
        False,
    )
    for wrong in ["van", "covet=fast", "covet=25@1", "spaceship=9"]:
        with pytest.raises(StuntError):
            parse_request(wrong, PLAN)


@pytest.mark.parametrize("stunt", STUNTS)
def test_tuning_runs_at_the_fastest_speed_used_while_filming(stunt):
    trailer = paths.load(stunt, "trailer.json")
    capture = _capture(stunt, trailer, trailer["takes"][1])
    assert capture["catchUp"] == CATCH_UP
    fastest = capture["rate"] * capture["catchUp"] / capture["fps"]
    assert filming_time_scale(trailer) == pytest.approx(fastest)


def test_editing_names_the_takes_that_are_not_filmed():
    with pytest.raises(StuntError, match="Not filmed yet. Run: stunts film bus 3_corkscrew$"):
        ramp_jump.edit("bus", ["3_corkscrew"])
