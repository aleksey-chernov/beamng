"""Works out where a film camera stood, from points measured in a frame.

A camera is x, y, z in metres on the street, yaw, pitch and roll in radians, focal length in pixels.
Pixels are those of marks.json, where the picture lies inside a thin border.
"""

from typing import NamedTuple

import numpy as np

PARAMETERS = ("x", "y", "z", "yaw", "pitch", "roll", "focal")
MARK_ACCURACY = 6  # pixels
MIN_DEPTH = 0.05
DERIVATIVE_STEPS = np.array([1e-4, 1e-4, 1e-4, 1e-6, 1e-6, 1e-6, 1e-2])
MAX_ROUNDS = 400
MAX_DAMPING = 1e12


class Picture(NamedTuple):
    left: float
    top: float
    width: float
    height: float


def axes(yaw: float, pitch: float, roll: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Forward, right, up. Yaw 0 looks along +y and turns right; positive roll is clockwise."""
    forward = np.array([np.sin(yaw) * np.cos(pitch), np.cos(yaw) * np.cos(pitch), np.sin(pitch)])
    right = np.array([np.cos(yaw), -np.sin(yaw), 0.0])
    up = np.cross(right, forward)
    return (
        forward,
        right * np.cos(roll) - up * np.sin(roll),
        up * np.cos(roll) + right * np.sin(roll),
    )


def project(camera, points, picture: Picture) -> np.ndarray:
    """The pixel at which the camera sees each point."""
    x, y, z, yaw, pitch, roll, focal = camera
    forward, right, up = axes(yaw, pitch, roll)
    offset = np.asarray(points, float) - np.array([x, y, z])
    depth = np.maximum(offset @ forward, MIN_DEPTH)
    across = picture.left + picture.width / 2 + focal * (offset @ right) / depth
    down = picture.top + picture.height / 2 - focal * (offset @ up) / depth
    return np.stack([across, down], 1)


def vertical_fov(focal: float, picture: Picture) -> float:
    return float(np.degrees(2 * np.arctan(picture.height / 2 / focal)))


def solve(
    points, pixels, guess, picture: Picture, known: dict[str, tuple[float, float]] | None = None
) -> tuple[np.ndarray, np.ndarray]:
    """Least squares (Levenberg-Marquardt). Returns the camera and the pixel error of each point.

    known: parameters known from elsewhere, as name: (value, accuracy).
    """
    pixels = np.asarray(pixels, float)
    camera = np.array(guess, float)
    priors = [(PARAMETERS.index(name), *prior) for name, prior in (known or {}).items()]

    def residuals(candidate: np.ndarray) -> np.ndarray:
        misses = (project(candidate, points, picture) - pixels).ravel() / MARK_ACCURACY
        strays = [(candidate[i] - value) / accuracy for i, value, accuracy in priors]
        return np.concatenate([misses, strays])

    def jacobian() -> np.ndarray:
        nudges = np.diag(DERIVATIVE_STEPS)
        columns = [(residuals(camera + nudge) - current) / nudge.sum() for nudge in nudges]
        return np.stack(columns, 1)

    damping = 1e-2
    current = residuals(camera)
    for _ in range(MAX_ROUNDS):
        J = jacobian()
        curvature = J.T @ J
        damped = curvature + damping * np.diag(np.diag(curvature) + 1e-9)
        step = np.linalg.solve(damped, -J.T @ current)
        proposed = residuals(camera + step)
        if proposed @ proposed < current @ current:
            camera = camera + step
            current = proposed
            damping *= 0.4
        else:
            damping *= 3
        if damping > MAX_DAMPING:
            break
    return camera, np.abs(project(camera, points, picture) - pixels).max(1)
