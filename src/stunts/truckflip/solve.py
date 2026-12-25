"""Puts the game's cameras where the film's cameras stood, and writes them to shots.json.

marks.json holds where parts of the rig are in frames of the film, measured by eye. For each marked
frame, find the moment the game's rig is at the film's angle, then the camera that puts the game's
rig on the film's marks.
"""

import json
from pathlib import Path

import numpy as np

from stunts.studio import paths
from stunts.studio.errors import StuntError
from stunts.studio.video import FPS
from stunts.truckflip import camera
from stunts.truckflip.recording import VANISHING_POINT, Flight

FIRST_PITCH = np.radians(8)
HEIGHT_ROUNDS = 4
FOCAL_ACCURACY = 1  # pixels
HEIGHT_ACCURACY = 0.05  # metres
ROLL_ACCURACY = 0.005  # radians
PUSH_MARGIN = 0.05  # seconds
FRAMES_PER_LINE = 10


def solve(stunt: str) -> None:
    marks = paths.load(stunt, "marks.json")
    push = paths.load(stunt, "stunt.json")["pushAt"]
    picture = camera.Picture(*marks["picture"])
    shots = [
        solve_shot(shot, load_flight(stunt, shot["name"]), push, picture) for shot in marks["shots"]
    ]
    write_shots(paths.STUNTS / stunt / "shots.json", shots)


def load_flight(stunt: str, shot: str) -> Flight:
    recording = paths.work_dir(stunt) / f"flight_{shot}.json"
    if not recording.exists():
        raise StuntError(f"{recording} is missing. Run stunts solve without --reuse-flights.")
    return Flight(json.loads(recording.read_text(encoding="utf-8")))


def solve_shot(shot: dict, flight: Flight, push: float, picture: camera.Picture) -> dict:
    anchors = time_anchors(shot, flight, push)
    keys = []
    for mark in shot["marks"]:
        time = float(smooth_map(np.array([mark["at"]]), anchors)[0])
        solved, errors = solve_camera(mark["points"], flight, time, shot, picture)
        x, y, z, yaw, pitch, roll, focal = solved
        frame = (mark["at"] - shot["from"]) * FPS
        angles = [np.degrees(yaw) % 360, np.degrees(pitch), np.degrees(roll)]
        keys.append([frame, x, y, z, *angles, camera.vertical_fov(focal, picture)])
        worst = dict(zip(mark["points"], np.round(errors).astype(int).tolist(), strict=True))
        print(
            f"{shot['name']} film {mark['at']:.2f} = game {time:.2f}, "
            f"trailer at {flight.trailer_angle(time):.0f} deg, errors in pixels {worst}"
        )
    return {
        "name": shot["name"],
        "film": [shot["from"], shot["to"]],
        "cam": [[float(value) for value in key] for key in keys],
        "frames": smooth_map(film_times(shot), anchors).tolist(),
    }


def film_times(shot: dict) -> np.ndarray:
    return np.arange(shot["from"], shot["to"] - 1e-6, 1 / FPS)


def time_anchors(shot: dict, flight: Flight, push: float) -> list[tuple[float, float]]:
    """Moments of the film and the same moments in the game."""

    def when(degrees: float) -> float:
        return flight.when(degrees, after=push - PUSH_MARGIN)

    angles = shot["trailerAngles"]
    before = [(film, push + seconds) for film, seconds in shot.get("secondsAfterPush", [])]
    turning = [(film, when(degrees)) for film, degrees in angles]
    landing = turning[-1][1]
    after = [(film, landing + seconds) for film, seconds in shot.get("secondsAfterLanding", [])]
    return before + turning + after


def smooth_map(film: np.ndarray, anchors: list[tuple[float, float]]) -> np.ndarray:
    """Film time to game time: a monotone cubic, so the action never jumps in speed."""
    xs, ys = np.array(anchors, float).T
    widths = np.diff(xs)
    speeds = np.diff(ys) / widths
    inner = 2 / (1 / speeds[:-1] + 1 / speeds[1:])
    slopes = np.concatenate([speeds[:1], inner, speeds[-1:]])
    i = np.clip(np.searchsorted(xs, film) - 1, 0, len(widths) - 1)
    u = (film - xs[i]) / widths[i]
    return (
        (2 * u**3 - 3 * u**2 + 1) * ys[i]
        + (u**3 - 2 * u**2 + u) * widths[i] * slopes[i]
        + (-2 * u**3 + 3 * u**2) * ys[i + 1]
        + (u**3 - u**2) * widths[i] * slopes[i + 1]
    )


def solve_camera(
    marks: dict, flight: Flight, time: float, shot: dict, picture: camera.Picture
) -> tuple[np.ndarray, np.ndarray]:
    """The best of several starting places, since the solver can settle in a wrong one."""
    points = {name: flight.position(name, time) for name in marks}
    rig = np.mean([place for name, place in points.items() if name != VANISHING_POINT], 0)
    focal = shot["focalLength"]
    best = None
    for distance in shot["tryDistances"]:
        for side in shot["trySides"]:
            guess = np.array([rig[0] + side, rig[1] + distance, 0, 0, FIRST_PITCH, 0, focal])
            for _ in range(HEIGHT_ROUNDS):  # the road's height changes as the position settles
                guess[2] = flight.road_height(guess[0], guess[1]) + shot["cameraHeight"]
                if not guess[3]:
                    guess[3] = np.arctan2(rig[0] - guess[0], rig[1] - guess[1])
                known = {
                    "focal": (focal, FOCAL_ACCURACY),
                    "z": (guess[2], HEIGHT_ACCURACY),
                    "roll": (0, ROLL_ACCURACY),
                }
                guess, errors = camera.solve(
                    list(points.values()), list(marks.values()), guess, picture, known
                )
            if np.isfinite(errors).all() and (best is None or errors @ errors < best[1] @ best[1]):
                best = guess, errors
    if best is None:
        raise StuntError(f"{shot['name']}: no camera fits the marks at game time {time:.2f}")
    return best


def write_shots(path: Path, shots: list[dict]) -> None:
    path.write_text(
        f"[\n{',\n'.join(map(format_shot, shots))}\n]\n", encoding="utf-8", newline="\n"
    )


def format_shot(shot: dict) -> str:
    keys = ",\n".join(f"      [{numbers(key)}]" for key in shot["cam"])
    frames = shot["frames"]
    lines = [frames[i : i + FRAMES_PER_LINE] for i in range(0, len(frames), FRAMES_PER_LINE)]
    times = ",\n".join(f"      {numbers(line)}" for line in lines)
    return (
        f'  {{\n    "name": "{shot["name"]}",\n    "film": [{numbers(shot["film"])}],\n'
        f'    "cam": [\n{keys}\n    ],\n    "frames": [\n{times}\n    ]\n  }}'
    )


def numbers(values: list[float]) -> str:
    return ", ".join(json.dumps(round(value, 6)) for value in values)
