import numpy as np
import pytest

from stunts import choreography, ramp_jump
from stunts.studio.errors import StuntError

CLEAR = 5  # metres around the car when it appears


def test_every_ramp_jump_has_a_playground():
    for stunt in ("corkscrew", "bus"):
        assert ramp_jump.playground(stunt).config["runUp"] > 0


def test_only_the_bus_is_pushed():
    assert "boost" not in ramp_jump.playground("corkscrew").config
    assert ramp_jump.playground("bus").config["boost"]["speed"] == 36.5


@pytest.mark.parametrize("crew, stunt", [(ramp_jump, "corkscrew"), (choreography, "eralash")])
def test_an_unknown_car_is_refused(crew, stunt):
    with pytest.raises(StuntError):
        crew.playground(stunt, "spaceship")


def test_the_moskvich_starts_on_open_ground():
    config = choreography.playground("eralash").config
    shape = config["colonnade"]
    angles = np.radians(shape["firstAngle"] + shape["angleStep"] * np.arange(shape["columns"]))
    columns = [
        (shape["centre"][0] + r * np.cos(a), shape["centre"][1] + r * np.sin(a))
        for r in shape["rows"]
        for a in angles
    ]
    props = [spot[:2] for prop in config["scenery"]["props"] for spot in prop["at"]]
    ramps = [(kicker["x"], kicker["y"]) for kicker in config["kickers"]]
    x, y, _heading = config["cars"][0]["place"]
    assert min(np.hypot(x - a, y - b) for a, b in columns + props + ramps) > CLEAR


def test_nothing_stands_in_the_lane_through_the_ring():
    config = choreography.playground("eralash").config
    ring = config["fireRing"]
    others = [(k["x"], k["y"]) for k in config["kickers"] if k["x"] != ring["x"]]
    others += [car["place"][:2] for car in config["cars"][1:]]
    lane = [(ring["x"], y) for y in range(0, 130)]
    assert min(np.hypot(x - a, y - b) for x, y in lane for a, b in others) > 3


def test_the_chosen_car_is_not_parked_as_well():
    cars = choreography.playground("eralash", "yellow").config["cars"]
    assert len({car["config"] for car in cars}) == len(cars)


def test_the_ring_stands_between_its_two_ramps():
    config = choreography.playground("eralash").config
    ring = config["fireRing"]
    beside = [k["y"] for k in config["kickers"] if k["x"] == ring["x"]]
    assert min(beside) < ring["y"] < max(beside)
