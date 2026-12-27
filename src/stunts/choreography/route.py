"""Turns a car's hand-placed points into the timed path that the game's path follower drives.

A path is a list of [right, forward, speed] in metres and m/s, for the front of the car. Time 0, when
filming starts, is at the point numbered "now", or "late" seconds after that; the points before it are the run-up."""

import numpy as np

STEPS_PER_LEG = 40
INTERVAL = 0.1  # seconds between the points that the game gets


def timed(route: dict) -> list[dict]:
    """Evenly timed points { t, x, y } on a smooth curve through the path."""
    curve, speeds = _smooth(np.array(route["path"], dtype=float))
    lengths = np.hypot(*np.diff(curve, axis=0).T)
    times = np.concatenate([[0], np.cumsum(lengths / ((speeds[1:] + speeds[:-1]) / 2))])
    times -= times[route["now"] * STEPS_PER_LEG] - route.get("late", 0)
    even = np.arange(times[0], times[-1], INTERVAL)
    return [
        {"t": round(t, 3), "x": round(x, 3), "y": round(y, 3)}
        for t, x, y in zip(
            even.tolist(),
            np.interp(even, times, curve[:, 0]).tolist(),
            np.interp(even, times, curve[:, 1]).tolist(),
            strict=True,
        )
    ]


def on_path_until(car: dict) -> float:
    """When the car brakes to a halt, or spins: from the handbrake on, only the game knows where it goes."""
    driver = car.get("driver", {})
    return car["handbrake"][0][0] if driver.get("spin") else driver.get("stopAt", np.inf)


def _smooth(points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """A centripetal Catmull-Rom curve, which does not loop or overshoot between uneven points."""
    first, last = 2 * points[0] - points[1], 2 * points[-1] - points[-2]
    padded = np.vstack([first, points, last])
    knots = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(padded[:, :2], axis=0).T) ** 0.5)])
    pieces = []
    for i in range(1, len(padded) - 2):
        t = np.linspace(knots[i], knots[i + 1], STEPS_PER_LEG, endpoint=False)[:, None]
        k, p = knots[i - 1 : i + 3], padded[i - 1 : i + 3]
        a = [_between(t, k[j], k[j + 1], p[j], p[j + 1]) for j in range(3)]
        b = [_between(t, k[j], k[j + 2], a[j], a[j + 1]) for j in range(2)]
        pieces.append(_between(t, k[1], k[2], b[0], b[1]))
    curve = np.vstack([*pieces, points[-1:]])
    return curve[:, :2], np.maximum(curve[:, 2], 0.3)


def _between(t, start, end, first, second):
    return ((end - t) * first + (t - start) * second) / (end - start)
