"""What the game recorded of one flip. Metres on the street: x to the right, y ahead, z up."""

import numpy as np

# The rig's own points: metres right of its centreline, behind its reference node and above it.
RIG_POINTS = {
    "bumperR": ("truck", 1.2, -3.4, 0.0),
    "bumperL": ("truck", -1.2, -3.4, 0.0),
    "wheelL": ("truck", -1.2, -2.2, -0.76),
    "wheelR": ("truck", 1.2, -2.2, -0.76),
    "nose": ("truck", 0, -3.3, -0.3),
    "FTL": ("trailer", -1.3, -8.4, 2.9),
    "FTR": ("trailer", 1.3, -8.4, 2.9),
    "FBL": ("trailer", -1.3, -8.4, 0.0),
    "FBR": ("trailer", 1.3, -8.4, 0.0),
    "RTL": ("trailer", -1.3, 6.1, 2.9),
    "RTR": ("trailer", 1.3, 6.1, 2.9),
    "RBL": ("trailer", -1.3, 6.1, 0.0),
    "RBR": ("trailer", 1.3, 6.1, 0.0),
}
# The reference nodes are not on the centreline.
NODE_RIGHT_OF_CENTRE = {"truck": 0.4255, "trailer": 1.29}
VANISHING_POINT = "VP"
FAR_BEHIND = 1e5


def pitch_over(pose: dict) -> float:
    """Degrees turned over the nose: 0 on the wheels, 90 on the nose, 180 on the roof."""
    degrees = np.degrees(np.arctan2(-pose["f"][2], pose["u"][2]))
    return (degrees + 380) % 360 - 20  # -20 to 340, so a turn past the roof does not jump


class Flight:
    def __init__(self, recording: dict):
        self.samples = recording["samples"]
        self.road = np.array(recording["road"])
        self.times = np.array([sample["t"] for sample in self.samples])
        self.trailer_angles = np.array([pitch_over(sample["trailer"]) for sample in self.samples])

    def trailer_angle(self, time: float) -> float:
        return float(np.interp(time, self.times, self.trailer_angles))

    def when(self, degrees: float, after: float) -> float:
        """The first moment after the push at which the trailer has turned this far."""
        reached = (degrees <= self.trailer_angles) & (self.times > after)
        return float(self.times[np.argmax(reached)])

    def road_height(self, x: float, y: float) -> float:
        distance, _middle, pavement, left_lane = self.road.T
        return float(np.interp(y, distance, pavement if x < -4 else left_lane))

    def position(self, point: str, time: float) -> np.ndarray:
        if point == VANISHING_POINT:  # the far end of the street, behind the truck
            slope = (self.road_height(-2, 0) - self.road_height(-2, -60)) / 60
            return np.array([0, -FAR_BEHIND, -FAR_BEHIND * slope])
        part, right, behind, above = RIG_POINTS[point]
        forward = self._track(part, "f", time)
        up = self._track(part, "u", time)
        forward /= np.linalg.norm(forward)
        up /= np.linalg.norm(up)
        node = self._track(part, "p", time)
        across = np.cross(forward, up) * (right - NODE_RIGHT_OF_CENTRE[part])
        return node + across - forward * behind + up * above

    def _track(self, part: str, vector: str, time: float) -> np.ndarray:
        values = np.array([sample[part][vector] for sample in self.samples])
        return np.array([np.interp(time, self.times, values[:, axis]) for axis in range(3)])
