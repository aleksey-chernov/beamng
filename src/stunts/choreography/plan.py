"""Checks a take on paper: do the cars miss the columns and each other, and can tyres hold the turns?"""

from itertools import combinations

import numpy as np

from stunts.choreography import route

CAR_LENGTH, CAR_WIDTH = 4.2, 1.6
STEP = 0.05
GRIP = (
    12  # m/s² sideways; more than the Moskvich holds, but its driver slows down and cuts the corner
)


def columns(colonnade: dict) -> np.ndarray:
    angles = np.radians(
        colonnade["firstAngle"] + colonnade["angleStep"] * np.arange(colonnade["columns"])
    )
    circle = np.stack([np.cos(angles), np.sin(angles)], axis=1)
    return np.concatenate([colonnade["centre"] + radius * circle for radius in colonnade["rows"]])


def report(take: dict, colonnade: dict) -> dict:
    """Smallest gaps in metres and the hardest turn in m/s², while the camera runs."""
    clock = np.arange(-1.5, take["seconds"], STEP)
    bodies = {name: _bodies(car, clock) for name, car in take["cars"].items()}
    posts = columns(colonnade)
    half = colonnade["width"] * 0.6  # a square column, somewhere between its side and its corner
    to_column = {
        name: float(
            (np.linalg.norm(body[:, :, None] - posts, axis=-1)).min() - half - CAR_WIDTH / 2
        )
        for name, body in bodies.items()
    }
    to_car = {
        f"{a} and {b}": float(
            np.linalg.norm(bodies[a][:, :, None] - bodies[b][:, None], axis=-1).min() - CAR_WIDTH
        )
        for a, b in combinations(bodies, 2)
    }
    turns = {
        name: _hardest_turn(car)
        for name, car in take["cars"].items()
        if not car.get("handbrake")  # that car is meant to slide
    }
    return {"toColumn": to_column, "toCar": to_car, "turn": turns}


def _bodies(car: dict, clock: np.ndarray) -> np.ndarray:
    """Points along each car's middle line at each moment. The tail follows where the front was."""
    points = route.timed(car)
    times = [p["t"] for p in points]
    track = np.array([[p["x"], p["y"]] for p in points])
    along = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(track, axis=0).T))])
    front = np.interp(np.minimum(clock, route.on_path_until(car)), times, along)
    back = front[:, None] - np.linspace(CAR_WIDTH / 2, CAR_LENGTH - CAR_WIDTH / 2, 5)
    return np.stack([np.interp(back, along, track[:, axis]) for axis in (0, 1)], axis=-1)


def _hardest_turn(car: dict) -> float:
    track = np.array([[p["x"], p["y"]] for p in route.timed(car)])
    velocity = np.gradient(track, route.INTERVAL, axis=0)
    acceleration = np.gradient(velocity, route.INTERVAL, axis=0)
    speed = np.linalg.norm(velocity, axis=1)
    sideways = velocity[:, 0] * acceleration[:, 1] - velocity[:, 1] * acceleration[:, 0]
    return float(np.abs(sideways / speed)[2:-2].max())
