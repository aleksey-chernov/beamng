import os
from math import cos, radians, sin

import numpy as np
import pytest

from stunts import truckflip
from stunts.studio import frames, game, paths, video
from stunts.studio.errors import GameNotAnswering, LostRun, StuntError
from stunts.truckflip import camera
from stunts.truckflip.compare import check_clip, edited_movie
from stunts.truckflip.film import film_until_good, largest_angle_difference, roof_faults
from stunts.truckflip.solve import film_times, smooth_map

PICTURE = camera.Picture(17, 10, 972, 547)


def test_solver_recovers_a_known_camera():
    known = np.array([-5.0, 30.0, 0.8, radians(160), radians(8), 0.0, 1105.0])
    corners = [(x, y, z) for x in (-1.3, 1.3) for y in (0, -14) for z in (0.5, 4)]
    guess = [-3, 22, 0.8, radians(170), radians(5), 0, 1105]

    solved, errors = camera.solve(corners, camera.project(known, corners, PICTURE), guess, PICTURE)

    assert solved == pytest.approx(known, abs=1e-3)
    assert errors.max() < 1e-3


def test_a_known_focal_length_settles_a_view_that_does_not_show_it():
    """Head on to a flat thing, near with a wide lens looks the same as far with a long one."""
    known = np.array([0.0, -30.0, 2.0, 0.0, 0.0, 0.0, 1105.0])
    flat = [(x, 0, z) for x in (-1.3, 0, 1.3) for z in (0.5, 2, 4)]
    pixels = camera.project(known, flat, PICTURE)
    guess = [0, -20, 2, 0, 0, 0, 800]

    loose, errors = camera.solve(flat, pixels, guess, PICTURE)
    assert errors.max() < 0.1
    assert abs(loose[1] - known[1]) > 1

    pinned, errors = camera.solve(flat, pixels, guess, PICTURE, {"focal": (1105, 1)})
    assert errors.max() < 0.1
    assert pinned == pytest.approx(known, abs=0.05)


def test_time_map_never_runs_backwards_and_meets_its_anchors():
    anchors = [(35.6, 2.66), (36.75, 2.82), (37.0, 2.98), (37.5, 3.32), (37.7, 3.63), (40.2, 6.13)]
    film, game = zip(*anchors, strict=True)

    assert smooth_map(np.array(film), anchors) == pytest.approx(game)
    assert (np.diff(smooth_map(np.linspace(35.6, 40.2, 500), anchors)) > 0).all()


def test_time_map_does_not_jump_in_speed_at_an_anchor():
    anchors = [(0, 0), (1, 1), (2, 5), (3, 5.5)]
    step = 1e-5
    for anchor in (1, 2):
        before, at, after = smooth_map(np.array([anchor - step, anchor, anchor + step]), anchors)
        assert (at - before) / step == pytest.approx((after - at) / step, rel=1e-3)


def pose(degrees: float, sideways: float = 0) -> dict:
    turn = radians(degrees)
    return {
        "p": [sideways, 0, 0],
        "f": [0, cos(turn), -sin(turn)],
        "u": [0, sin(turn), cos(turn)],
    }


def rig(
    truck: float,
    trailer: float | None = None,
    sideways: float = 0,
    coupled: bool = True,
    time: float = 0,
) -> dict:
    """Both parts turned over the nose by some degrees, the trailer as far as the truck if not given."""
    return {
        "t": time,
        "truck": pose(truck, sideways),
        "trailer": pose(truck if trailer is None else trailer),
        "coupled": coupled,
    }


def test_rig_on_its_roof_is_accepted():
    assert roof_faults([rig(0), rig(180)]) == []


@pytest.mark.parametrize(
    ("samples", "fault"),
    [
        ([rig(0), rig(95, trailer=180)], "truck not on its roof"),
        ([rig(0), rig(180, trailer=95)], "trailer not on its roof"),
        ([rig(0), rig(180, coupled=False)], "came off"),
        ([rig(90, sideways=-3.5), rig(180)], "3.5 m sideways"),
    ],
)
def test_bad_landings_are_named(samples, fault):
    [found] = roof_faults(samples)
    assert fault in found


def test_angle_check_reads_the_picture_nearest_to_the_film():
    turning = [rig(10 * picture, time=picture / 5) for picture in range(10)]
    recording = {"samples": turning, "road": [], "times": [sample["t"] for sample in turning]}

    assert largest_angle_difference(recording, 34, [[34 + 3 / 30, 30]]) == pytest.approx(0)
    assert largest_angle_difference(recording, 34, [[34.1, 30], [34.2, 48]]) == pytest.approx(12)
    past_the_end = [[34 + 10 / 30, 90]]
    assert largest_angle_difference(recording, 34, past_the_end) == pytest.approx(0)


def test_solved_shots_belong_to_the_marks():
    shots = paths.load("truckflip", "shots.json")
    marks = paths.load("truckflip", "marks.json")["shots"]

    assert [shot["name"] for shot in shots] == [shot["name"] for shot in marks]
    for shot, marked in zip(shots, marks, strict=True):
        assert shot["film"] == [marked["from"], marked["to"]]
        assert len(shot["frames"]) == len(film_times(marked))
        assert len(shot["cam"]) == len(marked["marks"])


@pytest.fixture
def shot():
    return paths.load("truckflip", "shots.json")[1]


def like_the_film(shot: dict) -> list[dict]:
    marks = paths.load("truckflip", "marks.json")["shots"][1]
    pictures = [round((film - marks["from"]) * video.FPS) for film, _ in marks["trailerAngles"]]
    flight = [
        rig(degrees, time=shot["frames"][picture])
        for picture, (_, degrees) in zip(pictures, marks["trailerAngles"], strict=True)
    ]
    return [*flight, rig(180, time=shot["frames"][-1])]


@pytest.fixture
def filming(monkeypatch, shot):
    """Filming with a stand-in game: returns what each run gives, and counts the runs."""
    good = {"samples": like_the_film(shot), "road": [], "times": shot["frames"]}
    results, runs = [], []

    def run(*_arguments):
        runs.append(results.pop(0) if results else good)
        if isinstance(runs[-1], Exception):
            raise runs[-1]
        return runs[-1]

    monkeypatch.setattr(game, "run", run)
    for step in ("wait_until_saved", "check_shape", "contact_sheet"):
        monkeypatch.setattr(frames, step, lambda *_: None)
    return results, runs


@pytest.mark.parametrize(
    "bad",
    [
        pytest.param({"samples": [rig(180, trailer=95)]}, id="wrong flip"),
        pytest.param(LostRun("the game lost the run"), id="lost run"),
    ],
)
def test_a_bad_take_is_filmed_again(filming, shot, bad):
    results, runs = filming
    results.append(bad)
    assert film_until_good("truckflip", shot, draft=True)
    assert len(runs) == 2


@pytest.mark.parametrize("step", ["wait_until_saved", "check_shape"])
def test_bad_pictures_stop_the_shoot(monkeypatch, filming, shot, step):
    def refuse(*_arguments):
        raise StuntError("bad pictures")

    monkeypatch.setattr(frames, step, refuse)
    with pytest.raises(StuntError, match="bad pictures"):
        film_until_good("truckflip", shot, draft=True)
    assert len(filming[1]) == 1


def test_a_closed_game_stops_the_shoot(filming, shot):
    results, runs = filming
    results.append(GameNotAnswering())
    with pytest.raises(GameNotAnswering):
        film_until_good("truckflip", shot, draft=True)
    assert len(runs) == 1


def test_editing_names_the_shots_that_are_not_filmed():
    with pytest.raises(StuntError, match="Not filmed yet. Run: stunts film truckflip shot1 shot2$"):
        truckflip.edit("truckflip", [])


def test_comparing_needs_a_video_edited_after_filming():
    movie = paths.out_dir("truckflip") / "truckflip.mp4"
    movie.touch()
    picture = frames.picture("truckflip", "shot1", 0)
    picture.touch()
    shots = [{"name": "shot1"}]
    os.utime(movie, (2000, 2000))
    os.utime(picture, (1000, 1000))
    assert edited_movie("truckflip", shots) == movie

    os.utime(picture, (3000, 3000))
    with pytest.raises(StuntError, match="Run: stunts edit truckflip$"):
        edited_movie("truckflip", shots)


@pytest.mark.parametrize(
    ("size", "seconds", "fits"),
    [((1646, 926), 47.4, True), ((1920, 1080), 47.4, False), ((1646, 926), 30, False)],
)
def test_the_clip_must_fit_the_marks(monkeypatch, tmp_path, size, seconds, fits):
    monkeypatch.setattr(video, "size", lambda _: size)
    monkeypatch.setattr(video, "duration", lambda _: seconds)
    marks = paths.load("truckflip", "marks.json")
    if fits:
        check_clip(tmp_path / "clip.mp4", marks)
    else:
        with pytest.raises(StuntError, match=r"1646x926, at least 40.2 s long"):
            check_clip(tmp_path / "clip.mp4", marks)
