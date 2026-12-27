import re
from itertools import pairwise

import numpy as np
import pytest

from stunts.choreography import plan, route
from stunts.choreography.edit import in_film_order, picture_counts
from stunts.choreography.film import (
    BadTake,
    config_for,
    distance_off,
    judge,
    list_takes,
    picture_times,
)
from stunts.studio import paths

LUA = paths.MOD / "lua/ge/extensions/moviestunts"
SETTINGS = paths.load("eralash", "stunt.json")
SCENES = paths.load("eralash", "scenes.json")
TAKES = list_takes("eralash")
STRAIGHT = {"now": 1, "path": [[0, -10, 5], [0, 0, 5], [0, 20, 5]]}


def test_a_route_is_at_its_marked_point_at_time_zero():
    points = route.timed(STRAIGHT)
    assert points[0]["t"] == pytest.approx(-2)
    assert np.interp(0, [p["t"] for p in points], [p["y"] for p in points]) == pytest.approx(0)
    assert points[-1]["y"] == pytest.approx(20, abs=0.6)


def test_pictures_lie_further_apart_when_the_film_was_sped_up():
    assert picture_times({"fps": 30, "speedUp": 1.5}, {"seconds": 0.2}) == [0, 0.05, 0.1, 0.15]


@pytest.mark.parametrize("take", TAKES, ids=lambda take: take["name"])
def test_nothing_collides_on_paper(take):
    gaps = plan.report(take, SETTINGS["colonnade"])
    assert min(gaps["toColumn"].values()) > 0.5
    slides = {name for name, car in take["cars"].items() if car.get("handbrake")}
    for pair, gap in gaps["toCar"].items():
        # A sliding car strays from its line, so only filming can tell how close it really comes.
        assert gap > (0 if slides & set(pair.split(" and ")) else 0.5)
    assert max(gaps["turn"].values(), default=0) < plan.GRIP


@pytest.mark.parametrize("take", TAKES, ids=lambda take: take["name"])
def test_every_car_is_on_the_move_until_the_take_ends(take):
    for car in take["cars"].values():
        points = route.timed(car)
        assert points[0]["t"] <= -1.5
        assert points[-1]["t"] >= take["seconds"]


@pytest.mark.parametrize("take", TAKES, ids=lambda take: take["name"])
def test_a_take_lasts_as_long_as_its_shot_in_the_film(take):
    start, end = take["film"]
    assert take["seconds"] == pytest.approx((end - start) * take.get("speedUp", SCENES["speedUp"]))


def recording(y: float, damage: float = 0) -> dict:
    at_start = {"t": -1, "cars": {"car": {"x": 0, "y": -5, "damage": 9000}}}
    later = {"t": 1, "cars": {"car": {"x": 0, "y": y, "damage": 9000 + damage}}}
    return {"samples": [at_start, later]}


def test_a_late_or_damaged_car_spoils_the_take():
    path = route.timed(STRAIGHT)
    cars = {"car": {"path": path}}
    assert distance_off(recording(5)["samples"], "car", path) == pytest.approx(0, abs=0.01)
    judge(recording(5), cars)
    with pytest.raises(BadTake, match="off its cue"):
        judge(recording(-1), cars)
    with pytest.raises(BadTake, match="hit something"):
        judge(recording(5, damage=900), cars)


def test_a_car_that_already_spins_has_no_cue_but_may_not_hit_anything():
    cars = {"car": {"path": route.timed(STRAIGHT), "driver": {"spin": 1}, "handbrake": [[-0.5, 1]]}}
    judge(recording(-1), cars)
    with pytest.raises(BadTake, match="hit something"):
        judge(recording(-1, damage=900), cars)


def test_settings_are_read_by_lua():
    files = [LUA / "choreography.lua", *(LUA / "choreography").glob("*.lua")]
    names = set(re.findall(r"\.(\w+)", "\n".join(f.read_text(encoding="utf-8") for f in files)))
    config = config_for(SETTINGS, TAKES[0])
    assert set(config) <= names
    assert set(config["colonnade"]) <= names
    for car in config["cars"].values():
        assert set(car) <= names


@pytest.mark.parametrize(
    ("car", "until"),
    [
        ({}, float("inf")),
        ({"driver": {"stopAt": 2}, "handbrake": [[1, 1.5]]}, 2),
        ({"driver": {"stopAt": 2, "spin": 1}, "handbrake": [[1, 1.5]]}, 1),
    ],
)
def test_car_is_on_its_path_until_it_stops_or_spins(car, until):
    assert route.on_path_until(car) == until


def test_the_cut_follows_the_film_without_gaps():
    takes = in_film_order(list_takes("eralash"))
    for one, following in pairwise(takes):
        assert one["film"][1] == pytest.approx(following["film"][0], abs=0.02)
    length = takes[-1]["film"][1] - takes[0]["film"][0]
    assert sum(picture_counts(takes, SCENES["fps"])) == pytest.approx(length * SCENES["fps"], abs=1)
